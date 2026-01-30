# Network Widget

A premium Windows desktop application for monitoring and managing network adapters with a sleek, futuristic interface.

![Network Widget Screenshot](screenshots/app_preview.png)

## Features

- **Multi-Adapter Display** - View all Ethernet and Wi-Fi adapters in organized sections
- **Real-Time Status** - Connection state, IP addresses, signal strength, and link speed
- **Traffic Light Status Colors** - Green (excellent), Amber (degraded), Red (poor), Gray (disconnected/disabled)
- **Animated Glow Cards** - Circular cards with clockwise-traveling glow borders that reflect connection status
- **Wave Background** - Subtle animated greyscale gradient backdrop
- **Network Refresh Actions**:
  - Flush DNS
  - Release/Renew IP
  - Refresh Ethernet adapters
  - Refresh Wireless adapters
  - Full network refresh (requires admin for complete reset)

## Screenshots

| Main Interface | Status Colors |
|----------------|---------------|
| ![Main](screenshots/main.png) | ![Status](screenshots/status.png) |

## Installation

### Option 1: Download Pre-built Executable
1. Download `NetworkWidget.exe` from the [Releases](../../releases) page
2. Run the executable - no installation required

### Option 2: Run from Source
```bash
# Clone the repository
git clone https://github.com/yourusername/network-widget.git
cd network-widget

# Install dependencies
pip install PySide6

# Run the application
python app.py
```

### Option 3: Build Your Own Executable
```bash
# Install PyInstaller
pip install pyinstaller

# Build the executable
python -m PyInstaller --windowed --onefile --name "NetworkWidget" --icon "network_widget.ico" --add-data "net;net" --add-data "network_widget.ico;." app.py
```

## Requirements

- Windows 10/11
- Python 3.10+ (if running from source)
- PySide6 (if running from source)

## Usage

1. **View Adapters** - All network adapters are displayed in two sections: Wireless and Ethernet
2. **Check Status** - Each card shows:
   - Adapter name and type icon
   - Connection status
   - IPv4 address (if connected)
   - Signal strength % (Wi-Fi only)
   - Link speed in Mbps
3. **Refresh Status** - Click "Refresh Status" in the top bar to update adapter information
4. **Network Actions** - Use the bottom action bar:
   - `Flush DNS` - Clear DNS resolver cache
   - `Release/Renew IP` - Get a fresh IP address
   - `Refresh Ethernet` / `Refresh Wireless` - Refresh specific adapter types
   - `Refresh All Network Adapters` - Full network reset (some actions require admin)

## Status Color Guide

| Status | Color | Meaning |
|--------|-------|---------|
| Excellent | Green | Connected with strong signal (Wi-Fi 75%+) or full connectivity (Ethernet with IP + gateway) |
| Degraded | Amber | Connected but weak signal (Wi-Fi 40-74%) or missing gateway (Ethernet) |
| Poor | Red | Connected but very weak signal (Wi-Fi <40%) or no IP (Ethernet) |
| Disconnected | Gray | No network connection |
| Disabled | Dark Gray | Adapter is disabled |

## Project Structure

```
network_widget/
├── app.py              # Main application and UI
├── adapters.py         # Network adapter enumeration
├── glow_card.py        # Animated glow border card widget
├── wave_background.py  # Animated wave gradient background
├── net/
│   ├── __init__.py
│   └── actions.py      # Network refresh actions
├── network_widget.ico  # Application icon
└── dist/
    └── NetworkWidget.exe  # Built executable
```

## Tech Stack

- **Python 3** - Core language
- **PySide6 (Qt6)** - GUI framework
- **PowerShell** - Windows network adapter queries
- **PyInstaller** - Executable packaging

## License

MIT License - See [LICENSE](LICENSE) for details.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Acknowledgments

- Built with [PySide6](https://doc.qt.io/qtforpython/)
- Packaged with [PyInstaller](https://pyinstaller.org/)
