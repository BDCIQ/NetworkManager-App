"""
Module 1: Adapter Enumeration
Enumerates all network adapters on Windows and returns their status.
"""

import subprocess
import json
import re
from typing import List, Dict, Any, Optional


def _run_powershell(command: str) -> str:
    """Run a PowerShell command and return stdout."""
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW
    )
    return result.stdout


def _get_wifi_signal_strength() -> Dict[str, int]:
    """
    Get Wi-Fi signal strength for connected wireless adapters.
    Returns dict mapping interface name to signal percentage.
    """
    signals = {}
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        current_name = None
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.startswith("Name"):
                # Extract adapter name after colon
                match = re.match(r"Name\s*:\s*(.+)", line)
                if match:
                    current_name = match.group(1).strip()
            elif line.startswith("Signal") and current_name:
                # Extract signal percentage
                match = re.match(r"Signal\s*:\s*(\d+)%", line)
                if match:
                    signals[current_name] = int(match.group(1))
    except Exception:
        pass

    return signals


def _parse_link_speed_mbps(link_speed: Any) -> Optional[int]:
    """Parse link speed string (e.g., '1 Gbps', '100 Mbps') to Mbps integer."""
    if not link_speed:
        return None

    speed_str = str(link_speed).strip().lower()

    # Try to extract number and unit
    match = re.match(r"([\d.]+)\s*(gbps|mbps|kbps|bps)?", speed_str)
    if not match:
        return None

    try:
        value = float(match.group(1))
        unit = match.group(2) or "bps"

        if unit == "gbps":
            return int(value * 1000)
        elif unit == "mbps":
            return int(value)
        elif unit == "kbps":
            return int(value / 1000)
        else:  # bps
            return int(value / 1_000_000)
    except (ValueError, TypeError):
        return None


def _get_adapters_raw() -> List[Dict[str, Any]]:
    """Get raw adapter info from PowerShell Get-NetAdapter."""
    cmd = """
    Get-NetAdapter | Select-Object Name, InterfaceDescription, Status, MacAddress, LinkSpeed,
        @{N='Type';E={$_.InterfaceType}},
        @{N='MediaType';E={$_.MediaType}},
        @{N='PhysicalMediaType';E={$_.PhysicalMediaType}} |
    ConvertTo-Json -Compress
    """
    output = _run_powershell(cmd)
    if not output.strip():
        return []

    try:
        data = json.loads(output)
        # Ensure it's always a list
        if isinstance(data, dict):
            data = [data]
        return data
    except json.JSONDecodeError:
        return []


def _get_ip_addresses() -> Dict[str, List[str]]:
    """Get IPv4 addresses mapped by adapter name."""
    cmd = """
    Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -ne '127.0.0.1' } |
    Select-Object InterfaceAlias, IPAddress |
    ConvertTo-Json -Compress
    """
    output = _run_powershell(cmd)
    if not output.strip():
        return {}

    ip_map = {}
    try:
        data = json.loads(output)
        if isinstance(data, dict):
            data = [data]
        for entry in data:
            alias = entry.get("InterfaceAlias", "")
            ip = entry.get("IPAddress", "")
            if alias and ip:
                if alias not in ip_map:
                    ip_map[alias] = []
                ip_map[alias].append(ip)
    except json.JSONDecodeError:
        pass

    return ip_map


def _get_gateways() -> Dict[str, str]:
    """Get default gateway mapped by adapter name."""
    cmd = """
    Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
    Select-Object InterfaceAlias, NextHop |
    ConvertTo-Json -Compress
    """
    output = _run_powershell(cmd)
    if not output.strip():
        return {}

    gateway_map = {}
    try:
        data = json.loads(output)
        if isinstance(data, dict):
            data = [data]
        for entry in data:
            alias = entry.get("InterfaceAlias", "")
            gateway = entry.get("NextHop", "")
            if alias and gateway and gateway != "0.0.0.0":
                gateway_map[alias] = gateway
    except json.JSONDecodeError:
        pass

    return gateway_map


def _classify_adapter_type(adapter: Dict[str, Any]) -> str:
    """Classify adapter as wireless, ethernet, or other."""
    name = (adapter.get("Name") or "").lower()
    desc = (adapter.get("InterfaceDescription") or "").lower()
    physical_media = str(adapter.get("PhysicalMediaType") or "").lower()

    # Check for wireless indicators
    wireless_keywords = ["wi-fi", "wifi", "wireless", "wlan", "802.11"]
    for kw in wireless_keywords:
        if kw in name or kw in desc or kw in physical_media:
            return "wireless"

    # Check for ethernet indicators
    ethernet_keywords = ["ethernet", "eth", "lan", "gigabit", "10/100", "realtek", "intel(r) ethernet"]
    for kw in ethernet_keywords:
        if kw in name or kw in desc:
            return "ethernet"

    # Check physical media type numbers (Windows constants)
    # 9 = 802.3 (Ethernet), 10 = 802.5 (Token Ring), 14 = Wireless
    physical_type = adapter.get("PhysicalMediaType")
    if physical_type == 14 or "wireless" in str(physical_type).lower():
        return "wireless"
    if physical_type == 9 or "802.3" in str(physical_type):
        return "ethernet"

    return "other"


def get_adapters() -> List[Dict[str, Any]]:
    """
    Enumerate all network adapters and return their status.

    Returns:
        List of dicts, each containing:
            - name: str - Adapter display name
            - type: str - "wireless", "ethernet", or "other"
            - enabled: bool - Whether adapter is enabled
            - connected: bool - Whether adapter has active connection
            - ip: str | None - Primary IPv4 address
            - gateway: str | None - Default gateway address
            - signal_strength: int | None - Wi-Fi signal % (0-100), None for non-wireless
            - link_speed_mbps: int | None - Link speed in Mbps
    """
    raw_adapters = _get_adapters_raw()
    ip_addresses = _get_ip_addresses()
    gateways = _get_gateways()
    wifi_signals = _get_wifi_signal_strength()

    adapters = []

    for raw in raw_adapters:
        name = raw.get("Name", "Unknown")
        status = raw.get("Status", "").lower()

        adapter_type = _classify_adapter_type(raw)
        enabled = status != "disabled"
        connected = status == "up"

        # Get IP (first one if multiple)
        ip_list = ip_addresses.get(name, [])
        ip = ip_list[0] if ip_list else None

        # Get gateway
        gateway = gateways.get(name)

        # Get signal strength (only for wireless)
        signal_strength = None
        if adapter_type == "wireless":
            signal_strength = wifi_signals.get(name)

        # Get link speed
        link_speed_mbps = _parse_link_speed_mbps(raw.get("LinkSpeed"))

        adapters.append({
            "name": name,
            "type": adapter_type,
            "enabled": enabled,
            "connected": connected,
            "ip": ip,
            "gateway": gateway,
            "signal_strength": signal_strength,
            "link_speed_mbps": link_speed_mbps
        })

    return adapters


if __name__ == "__main__":
    # Test output when run directly
    import pprint
    print("Enumerating network adapters...\n")
    result = get_adapters()
    pprint.pprint(result)
