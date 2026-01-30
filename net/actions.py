"""
Module 2: Network Actions Backend
Functions for network refresh operations with on-demand admin elevation.
"""

import subprocess
import ctypes
import sys
import os
from typing import Optional, Tuple, List
from dataclasses import dataclass
from enum import Enum


class ActionResult:
    """Result of a network action."""

    def __init__(self, success: bool, message: str, details: str = ""):
        self.success = success
        self.message = message
        self.details = details

    def __repr__(self):
        status = "SUCCESS" if self.success else "FAILED"
        return f"ActionResult({status}: {self.message})"


def _run_command(command: str, require_admin: bool = False) -> Tuple[bool, str, str]:
    """
    Run a command and return (success, stdout, stderr).

    Args:
        command: Command to run
        require_admin: If True and not elevated, will fail with appropriate message

    Returns:
        Tuple of (success, stdout, stderr)
    """
    if require_admin and not is_admin():
        return False, "", "This action requires administrator privileges."

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        success = result.returncode == 0
        return success, result.stdout.strip(), result.stderr.strip()
    except Exception as e:
        return False, "", str(e)


def _run_powershell(command: str, require_admin: bool = False) -> Tuple[bool, str, str]:
    """Run a PowerShell command and return (success, stdout, stderr)."""
    if require_admin and not is_admin():
        return False, "", "This action requires administrator privileges."

    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        success = result.returncode == 0
        return success, result.stdout.strip(), result.stderr.strip()
    except Exception as e:
        return False, "", str(e)


def is_admin() -> bool:
    """Check if the current process has administrator privileges."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def request_admin_elevation() -> bool:
    """
    Request elevation by relaunching the script as admin.
    Returns True if elevation was requested (app will restart).
    Returns False if already admin or elevation failed.
    """
    if is_admin():
        return False

    try:
        # Relaunch with admin rights
        ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            sys.executable,
            " ".join(sys.argv),
            None,
            1  # SW_SHOWNORMAL
        )
        return True
    except Exception:
        return False


# =============================================================================
# GRANULAR ACTIONS
# =============================================================================

def flush_dns() -> ActionResult:
    """
    Flush the DNS resolver cache.
    Does NOT require admin on Windows 10+.
    """
    success, stdout, stderr = _run_command("ipconfig /flushdns")

    if success:
        return ActionResult(True, "DNS cache flushed successfully", stdout)
    else:
        return ActionResult(False, "Failed to flush DNS cache", stderr or stdout)


def release_ip(adapter_name: Optional[str] = None) -> ActionResult:
    """
    Release IP address for an adapter or all adapters.

    Args:
        adapter_name: Specific adapter name, or None for all adapters
    """
    if adapter_name:
        # Release specific adapter
        cmd = f'ipconfig /release "{adapter_name}"'
    else:
        # Release all adapters
        cmd = "ipconfig /release"

    success, stdout, stderr = _run_command(cmd)

    if success:
        target = adapter_name or "all adapters"
        return ActionResult(True, f"IP released for {target}", stdout)
    else:
        return ActionResult(False, "Failed to release IP", stderr or stdout)


def renew_ip(adapter_name: Optional[str] = None) -> ActionResult:
    """
    Renew IP address for an adapter or all adapters.

    Args:
        adapter_name: Specific adapter name, or None for all adapters
    """
    if adapter_name:
        # Renew specific adapter
        cmd = f'ipconfig /renew "{adapter_name}"'
    else:
        # Renew all adapters
        cmd = "ipconfig /renew"

    success, stdout, stderr = _run_command(cmd)

    if success:
        target = adapter_name or "all adapters"
        return ActionResult(True, f"IP renewed for {target}", stdout)
    else:
        return ActionResult(False, "Failed to renew IP", stderr or stdout)


def release_renew_ip(adapter_name: Optional[str] = None) -> ActionResult:
    """
    Release and renew IP address for an adapter or all adapters.

    Args:
        adapter_name: Specific adapter name, or None for all adapters
    """
    release_result = release_ip(adapter_name)
    if not release_result.success:
        return release_result

    renew_result = renew_ip(adapter_name)
    if not renew_result.success:
        return renew_result

    target = adapter_name or "all adapters"
    return ActionResult(
        True,
        f"IP released and renewed for {target}",
        f"Release: {release_result.details}\nRenew: {renew_result.details}"
    )


def disable_adapter(adapter_name: str) -> ActionResult:
    """
    Disable a network adapter.
    REQUIRES ADMIN.

    Args:
        adapter_name: Name of the adapter to disable
    """
    cmd = f'Disable-NetAdapter -Name "{adapter_name}" -Confirm:$false'
    success, stdout, stderr = _run_powershell(cmd, require_admin=True)

    if success:
        return ActionResult(True, f"Adapter '{adapter_name}' disabled", stdout)
    else:
        return ActionResult(False, f"Failed to disable adapter '{adapter_name}'", stderr or stdout)


def enable_adapter(adapter_name: str) -> ActionResult:
    """
    Enable a network adapter.
    REQUIRES ADMIN.

    Args:
        adapter_name: Name of the adapter to enable
    """
    cmd = f'Enable-NetAdapter -Name "{adapter_name}" -Confirm:$false'
    success, stdout, stderr = _run_powershell(cmd, require_admin=True)

    if success:
        return ActionResult(True, f"Adapter '{adapter_name}' enabled", stdout)
    else:
        return ActionResult(False, f"Failed to enable adapter '{adapter_name}'", stderr or stdout)


def restart_adapter(adapter_name: str) -> ActionResult:
    """
    Disable and re-enable a network adapter.
    REQUIRES ADMIN.

    Args:
        adapter_name: Name of the adapter to restart
    """
    disable_result = disable_adapter(adapter_name)
    if not disable_result.success:
        return disable_result

    # Brief pause to ensure adapter fully disables
    import time
    time.sleep(1)

    enable_result = enable_adapter(adapter_name)
    if not enable_result.success:
        return enable_result

    return ActionResult(
        True,
        f"Adapter '{adapter_name}' restarted",
        f"Disable: {disable_result.details}\nEnable: {enable_result.details}"
    )


def reset_winsock() -> ActionResult:
    """
    Reset Winsock catalog to clean state.
    REQUIRES ADMIN.
    Note: May require system restart to take full effect.
    """
    success, stdout, stderr = _run_command("netsh winsock reset", require_admin=True)

    if success:
        return ActionResult(
            True,
            "Winsock reset successfully (restart may be required)",
            stdout
        )
    else:
        return ActionResult(False, "Failed to reset Winsock", stderr or stdout)


def reset_ip_stack() -> ActionResult:
    """
    Reset TCP/IP stack.
    REQUIRES ADMIN.
    Note: May require system restart to take full effect.
    """
    success, stdout, stderr = _run_command("netsh int ip reset", require_admin=True)

    if success:
        return ActionResult(
            True,
            "IP stack reset successfully (restart may be required)",
            stdout
        )
    else:
        return ActionResult(False, "Failed to reset IP stack", stderr or stdout)


# =============================================================================
# COMBO ACTIONS (for UI buttons)
# =============================================================================

def refresh_adapter(adapter_name: str) -> ActionResult:
    """
    Refresh a single adapter: flush DNS + release/renew IP.
    Used for per-adapter refresh buttons.

    Args:
        adapter_name: Name of the adapter to refresh
    """
    results = []

    # Flush DNS (affects all, but good to do)
    dns_result = flush_dns()
    results.append(f"DNS: {dns_result.message}")

    # Release/renew IP for this adapter
    ip_result = release_renew_ip(adapter_name)
    results.append(f"IP: {ip_result.message}")

    all_success = dns_result.success and ip_result.success

    return ActionResult(
        all_success,
        f"Adapter '{adapter_name}' refreshed" if all_success else f"Partial refresh for '{adapter_name}'",
        "\n".join(results)
    )


def refresh_ethernet() -> ActionResult:
    """
    Refresh all Ethernet adapters: flush DNS + release/renew IP for ethernet adapters.
    Used for 'Refresh Ethernet' button.
    """
    # Import here to avoid circular imports
    from adapters import get_adapters

    results = []

    # Flush DNS
    dns_result = flush_dns()
    results.append(f"DNS: {dns_result.message}")

    # Get ethernet adapters
    adapters = get_adapters()
    ethernet_adapters = [a for a in adapters if a.get("type") == "ethernet" and a.get("enabled")]

    if not ethernet_adapters:
        return ActionResult(
            dns_result.success,
            "No enabled Ethernet adapters found",
            "\n".join(results)
        )

    # Release/renew each ethernet adapter
    all_success = dns_result.success
    for adapter in ethernet_adapters:
        name = adapter.get("name")
        ip_result = release_renew_ip(name)
        results.append(f"{name}: {ip_result.message}")
        all_success = all_success and ip_result.success

    return ActionResult(
        all_success,
        "Ethernet adapters refreshed" if all_success else "Partial Ethernet refresh",
        "\n".join(results)
    )


def refresh_wireless() -> ActionResult:
    """
    Refresh all Wireless adapters: flush DNS + release/renew IP for wireless adapters.
    Used for 'Refresh Wireless' button.
    """
    # Import here to avoid circular imports
    from adapters import get_adapters

    results = []

    # Flush DNS
    dns_result = flush_dns()
    results.append(f"DNS: {dns_result.message}")

    # Get wireless adapters
    adapters = get_adapters()
    wireless_adapters = [a for a in adapters if a.get("type") == "wireless" and a.get("enabled")]

    if not wireless_adapters:
        return ActionResult(
            dns_result.success,
            "No enabled Wireless adapters found",
            "\n".join(results)
        )

    # Release/renew each wireless adapter
    all_success = dns_result.success
    for adapter in wireless_adapters:
        name = adapter.get("name")
        ip_result = release_renew_ip(name)
        results.append(f"{name}: {ip_result.message}")
        all_success = all_success and ip_result.success

    return ActionResult(
        all_success,
        "Wireless adapters refreshed" if all_success else "Partial Wireless refresh",
        "\n".join(results)
    )


def refresh_all_network() -> ActionResult:
    """
    Full network refresh: DNS flush + IP renew all + restart adapters + Winsock reset.
    REQUIRES ADMIN for full effect.
    Used for 'Refresh All Network Adapters' button.
    """
    # Import here to avoid circular imports
    from adapters import get_adapters

    results = []
    all_success = True

    # 1. Flush DNS
    dns_result = flush_dns()
    results.append(f"1. DNS Flush: {dns_result.message}")
    all_success = all_success and dns_result.success

    # 2. Release/Renew all IPs
    ip_result = release_renew_ip()
    results.append(f"2. IP Release/Renew: {ip_result.message}")
    all_success = all_success and ip_result.success

    # 3. Restart all enabled adapters (requires admin)
    if is_admin():
        adapters = get_adapters()
        enabled_adapters = [a for a in adapters if a.get("enabled")]

        for adapter in enabled_adapters:
            name = adapter.get("name")
            restart_result = restart_adapter(name)
            results.append(f"3. Restart {name}: {restart_result.message}")
            all_success = all_success and restart_result.success

        # 4. Winsock reset (requires admin)
        winsock_result = reset_winsock()
        results.append(f"4. Winsock Reset: {winsock_result.message}")
        all_success = all_success and winsock_result.success
    else:
        results.append("3. Adapter Restart: Skipped (requires admin)")
        results.append("4. Winsock Reset: Skipped (requires admin)")
        results.append("Note: Run as administrator for full reset")

    return ActionResult(
        all_success,
        "Full network refresh completed" if all_success else "Partial network refresh (some actions require admin)",
        "\n".join(results)
    )


# =============================================================================
# TEST / CLI
# =============================================================================

if __name__ == "__main__":
    print("Network Actions Module")
    print("=" * 50)
    print(f"Running as admin: {is_admin()}")
    print()

    # Test flush DNS (should work without admin)
    print("Testing flush_dns()...")
    result = flush_dns()
    print(f"  {result}")
    print(f"  Details: {result.details}")
    print()

    # Show available actions
    print("Available actions:")
    print("  - flush_dns()")
    print("  - release_ip(adapter_name=None)")
    print("  - renew_ip(adapter_name=None)")
    print("  - release_renew_ip(adapter_name=None)")
    print("  - disable_adapter(adapter_name)  [ADMIN]")
    print("  - enable_adapter(adapter_name)   [ADMIN]")
    print("  - restart_adapter(adapter_name)  [ADMIN]")
    print("  - reset_winsock()                [ADMIN]")
    print("  - reset_ip_stack()               [ADMIN]")
    print()
    print("Combo actions:")
    print("  - refresh_adapter(adapter_name)")
    print("  - refresh_ethernet()")
    print("  - refresh_wireless()")
    print("  - refresh_all_network()          [ADMIN for full]")
