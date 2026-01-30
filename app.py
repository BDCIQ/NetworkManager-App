"""
Module 3: UI Skeleton with Actions Wired
PySide6 main window with premium futuristic theme and animated glow cards.
"""

import sys
from datetime import datetime
from typing import List, Dict, Any, Callable, Optional
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QScrollArea, QFrame, QGridLayout
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QFont, QFontMetrics, QColor, QIcon
import os

from adapters import get_adapters
from net.actions import (
    flush_dns, release_renew_ip,
    refresh_ethernet, refresh_wireless, refresh_all_network,
    ActionResult
)
from wave_background import WaveBackground
from glow_card import GlowCard


# Theme colors - Premium futuristic with white cards
COLORS = {
    "bg_base": "#1E1E1E",
    "card_bg": "#FFFFFF",
    "text_primary": "#1A1A1A",  # Black text on white cards
    "text_secondary": "#666666",
    "button_bg": "#FFFFFF",
    "button_text": "#1A1A1A",
    "button_hover": "#F0F0F0",
    "border": "#2A3642",
    # Status colors
    "excellent": "#2ECC71",
    "degraded": "#F1C40F",
    "poor": "#E74C3C",
    "disconnected": "#7F8C8D",
    "disabled": "#555555",
}


def sort_wireless_adapters(adapters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Sort wireless: connected first, then signal desc, then speed desc, disabled last."""
    def sort_key(a):
        disabled_rank = 0 if a.get("enabled", False) else 1
        connected_rank = 0 if a.get("connected", False) else 1
        signal = a.get("signal_strength")
        signal_rank = -(signal if signal is not None else -1)
        speed = a.get("link_speed_mbps")
        speed_rank = -(speed if speed is not None else -1)
        return (disabled_rank, connected_rank, signal_rank, speed_rank)
    return sorted(adapters, key=sort_key)


def sort_ethernet_adapters(adapters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Sort ethernet: connected first, then speed desc, disabled last."""
    def sort_key(a):
        disabled_rank = 0 if a.get("enabled", False) else 1
        connected_rank = 0 if a.get("connected", False) else 1
        speed = a.get("link_speed_mbps")
        speed_rank = -(speed if speed is not None else -1)
        return (disabled_rank, connected_rank, speed_rank)
    return sorted(adapters, key=sort_key)


def get_adapter_status(adapter: Dict[str, Any]) -> str:
    """Determine status string for an adapter."""
    if not adapter.get("enabled", False):
        return "disabled"
    if not adapter.get("connected", False):
        return "disconnected"

    if adapter.get("type") == "wireless":
        signal = adapter.get("signal_strength")
        if signal is not None:
            if signal >= 75:
                return "excellent"
            elif signal >= 40:
                return "degraded"
            else:
                return "poor"
        return "disconnected"
    else:
        has_ip = adapter.get("ip") is not None
        has_gateway = adapter.get("gateway") is not None
        if has_ip and has_gateway:
            return "excellent"
        elif has_ip:
            return "degraded"
        else:
            return "poor"


class ActionWorker(QThread):
    """Worker thread for running network actions without freezing UI."""
    finished = Signal(object)  # Emits ActionResult

    def __init__(self, action_func: Callable, *args):
        super().__init__()
        self.action_func = action_func
        self.args = args

    def run(self):
        try:
            result = self.action_func(*self.args)
            self.finished.emit(result)
        except Exception as e:
            self.finished.emit(ActionResult(False, f"Error: {str(e)}", ""))


class ToastWidget(QFrame):
    """Toast notification widget for showing action results."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()
        self.hide_timer = QTimer()
        self.hide_timer.timeout.connect(self.hide)

    def setup_ui(self):
        self.setFixedHeight(50)
        self.setStyleSheet("""
            QFrame {
                background-color: #2A2A2A;
                border: 1px solid #444444;
                border-radius: 8px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)

        self.icon_label = QLabel()
        self.icon_label.setFont(QFont("Segoe UI", 14))
        self.icon_label.setStyleSheet("background: transparent;")

        self.message_label = QLabel()
        self.message_label.setFont(QFont("Segoe UI", 10))
        self.message_label.setStyleSheet("color: #FFFFFF; background: transparent;")

        layout.addWidget(self.icon_label)
        layout.addWidget(self.message_label, 1)

        self.hide()

    def show_message(self, success: bool, message: str, duration_ms: int = 4000):
        """Show a toast message."""
        self.icon_label.setText("✓" if success else "✗")
        icon_color = COLORS['excellent'] if success else COLORS['poor']
        self.icon_label.setStyleSheet(f"color: {icon_color}; background: transparent;")
        self.message_label.setText(message)
        self.show()
        self.hide_timer.start(duration_ms)


class TopBar(QWidget):
    """Top bar with title, last refresh time, and refresh status button."""
    refresh_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setup_ui()

    def setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)

        title_layout = QVBoxLayout()
        title_layout.setSpacing(4)

        self.title_label = QLabel("Network Control")
        self.title_label.setFont(QFont("Segoe UI", 20, QFont.Bold))
        self.title_label.setStyleSheet("color: #FFFFFF; background: transparent;")

        self.subtitle_label = QLabel(f"Last refresh: {datetime.now().strftime('%H:%M:%S')}")
        self.subtitle_label.setFont(QFont("Segoe UI", 10))
        self.subtitle_label.setStyleSheet("color: #AAAAAA; background: transparent;")

        title_layout.addWidget(self.title_label)
        title_layout.addWidget(self.subtitle_label)

        self.refresh_btn = QPushButton("Refresh Status")
        btn_font = QFont("Segoe UI", 10)
        self.refresh_btn.setFont(btn_font)
        self.refresh_btn.setCursor(Qt.PointingHandCursor)

        # Compute minimum height using QFontMetrics for DPI-aware sizing
        fm = QFontMetrics(btn_font)
        text_height = fm.height()
        v_padding = 10  # matches stylesheet padding
        min_height = text_height + (v_padding * 2)
        self.refresh_btn.setMinimumHeight(min_height)

        self.refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['button_bg']};
                color: {COLORS['button_text']};
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: {COLORS['button_hover']};
            }}
            QPushButton:pressed {{
                background-color: #E0E0E0;
            }}
            QPushButton:disabled {{
                background-color: #666666;
                color: #999999;
            }}
        """)
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)

        layout.addLayout(title_layout)
        layout.addStretch()
        layout.addWidget(self.refresh_btn)

    def update_timestamp(self):
        self.subtitle_label.setText(f"Last refresh: {datetime.now().strftime('%H:%M:%S')}")


class AdapterCard(GlowCard):
    """Circular adapter card widget with animated glowing border."""

    def __init__(self, adapter: Dict[str, Any], parent=None):
        self.adapter = adapter
        self.adapter_name = adapter.get("name", "Unknown")
        self._adapter_status = get_adapter_status(adapter)

        # Initialize GlowCard with status
        super().__init__(status=self._adapter_status, parent=parent)
        self.setup_ui()

    def setup_ui(self):
        # Circular card size - larger to prevent glow clipping
        self.setFixedSize(200, 200)

        layout = QVBoxLayout(self)
        # Margins for circular content area (inscribed in circle)
        layout.setContentsMargins(45, 40, 45, 40)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignCenter)

        adapter_type = self.adapter.get("type", "other")

        # Icon at top
        icon_text = "📶" if adapter_type == "wireless" else "🔌"
        icon_label = QLabel(icon_text)
        icon_label.setFont(QFont("Segoe UI", 20))
        icon_label.setStyleSheet("background: transparent;")
        icon_label.setAlignment(Qt.AlignCenter)

        # Adapter name
        name_label = QLabel(self.adapter_name)
        name_label.setFont(QFont("Segoe UI", 9, QFont.Bold))
        name_label.setStyleSheet(f"color: {COLORS['text_primary']}; background: transparent;")
        name_label.setAlignment(Qt.AlignCenter)
        name_label.setWordWrap(True)

        # Status indicator
        status_color = COLORS.get(self._adapter_status, COLORS['disconnected'])
        status_label = QLabel(f"● {self._adapter_status.capitalize()}")
        status_label.setFont(QFont("Segoe UI", 8))
        status_label.setStyleSheet(f"color: {status_color}; background: transparent;")
        status_label.setAlignment(Qt.AlignCenter)

        # IP address (shortened)
        ip = self.adapter.get("ip")
        ip_text = ip if ip else "—"
        ip_label = QLabel(ip_text)
        ip_label.setFont(QFont("Consolas", 7))
        ip_label.setStyleSheet(f"color: {COLORS['text_secondary']}; background: transparent;")
        ip_label.setAlignment(Qt.AlignCenter)

        # Extra info - show signal AND speed for wireless, just speed for ethernet
        extra_parts = []
        signal = self.adapter.get("signal_strength")
        speed = self.adapter.get("link_speed_mbps")

        if adapter_type == "wireless" and signal is not None:
            extra_parts.append(f"{signal}%")
        if speed is not None:
            extra_parts.append(f"{speed} Mbps")

        extra_text = " · ".join(extra_parts) if extra_parts else ""

        extra_label = QLabel(extra_text)
        extra_label.setFont(QFont("Consolas", 7))
        extra_label.setStyleSheet(f"color: {COLORS['text_secondary']}; background: transparent;")
        extra_label.setAlignment(Qt.AlignCenter)

        # Assemble layout - centered vertically
        layout.addWidget(icon_label)
        layout.addWidget(name_label)
        layout.addWidget(status_label)
        layout.addWidget(ip_label)
        if extra_text:
            layout.addWidget(extra_label)


class AdapterSection(QWidget):
    """A titled section containing a horizontal row of circular adapter cards."""

    def __init__(self, title: str, adapters: List[Dict[str, Any]], parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.title = title
        self.adapters = adapters
        self.cards: List[AdapterCard] = []
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 16)
        layout.setSpacing(12)

        title_label = QLabel(self.title)
        title_label.setFont(QFont("Segoe UI", 14, QFont.Bold))
        title_label.setStyleSheet("color: #FFFFFF; background: transparent;")
        layout.addWidget(title_label)

        # Horizontal layout for circular cards
        cards_widget = QWidget()
        cards_widget.setStyleSheet("background-color: transparent;")
        self.cards_layout = QHBoxLayout(cards_widget)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(10)
        self.cards_layout.setAlignment(Qt.AlignLeft)

        for adapter in self.adapters:
            card = AdapterCard(adapter)
            self.cards.append(card)
            self.cards_layout.addWidget(card)

        self.cards_layout.addStretch()
        layout.addWidget(cards_widget)


class AdapterSectionsContainer(QScrollArea):
    """Scrollable container with Wireless and Ethernet sections."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.wireless_section: Optional[AdapterSection] = None
        self.ethernet_section: Optional[AdapterSection] = None
        self.setup_ui()

    def setup_ui(self):
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(f"""
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QWidget {{
                background: transparent;
            }}
            QScrollBar:vertical {{
                background-color: rgba(15, 26, 36, 0.5);
                width: 8px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {COLORS['border']};
                border-radius: 4px;
                min-height: 40px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)

        self.container = QWidget()
        self.container.setAttribute(Qt.WA_TranslucentBackground)
        self.main_layout = QVBoxLayout(self.container)
        self.main_layout.setContentsMargins(24, 8, 24, 8)
        self.main_layout.setSpacing(24)

        self.setWidget(self.container)
        self.load_adapters()

    def load_adapters(self):
        """Load adapters from system and populate sections."""
        # Clear existing sections
        while self.main_layout.count():
            item = self.main_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self.wireless_section = None
        self.ethernet_section = None

        # Get real adapter data
        all_adapters = get_adapters()

        wireless = [a for a in all_adapters if a.get("type") == "wireless"]
        ethernet = [a for a in all_adapters if a.get("type") == "ethernet"]

        wireless_sorted = sort_wireless_adapters(wireless)
        ethernet_sorted = sort_ethernet_adapters(ethernet)

        if wireless_sorted:
            self.wireless_section = AdapterSection("Wireless", wireless_sorted)
            self.main_layout.addWidget(self.wireless_section)

        if ethernet_sorted:
            self.ethernet_section = AdapterSection("Ethernet", ethernet_sorted)
            self.main_layout.addWidget(self.ethernet_section)

        self.main_layout.addStretch()


class BottomActionBar(QWidget):
    """Bottom bar with action buttons."""
    flush_dns_requested = Signal()
    release_renew_requested = Signal()
    refresh_ethernet_requested = Signal()
    refresh_wireless_requested = Signal()
    refresh_all_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(12)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        self.flush_dns_btn = self.create_secondary_button("Flush DNS")
        self.release_renew_btn = self.create_secondary_button("Release/Renew IP")
        self.refresh_ethernet_btn = self.create_secondary_button("Refresh Ethernet")
        self.refresh_wireless_btn = self.create_secondary_button("Refresh Wireless")

        self.flush_dns_btn.clicked.connect(self.flush_dns_requested.emit)
        self.release_renew_btn.clicked.connect(self.release_renew_requested.emit)
        self.refresh_ethernet_btn.clicked.connect(self.refresh_ethernet_requested.emit)
        self.refresh_wireless_btn.clicked.connect(self.refresh_wireless_requested.emit)

        top_row.addWidget(self.flush_dns_btn)
        top_row.addWidget(self.release_renew_btn)
        top_row.addStretch()
        top_row.addWidget(self.refresh_ethernet_btn)
        top_row.addWidget(self.refresh_wireless_btn)

        self.refresh_all_btn = QPushButton("Refresh All Network Adapters")
        btn_font = QFont("Segoe UI", 12, QFont.Bold)
        self.refresh_all_btn.setFont(btn_font)
        self.refresh_all_btn.setCursor(Qt.PointingHandCursor)

        # Compute minimum height using QFontMetrics for DPI-aware sizing
        fm = QFontMetrics(btn_font)
        text_height = fm.height()
        v_padding = 14  # matches stylesheet padding
        min_height = text_height + (v_padding * 2)
        self.refresh_all_btn.setMinimumHeight(min_height)

        self.refresh_all_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['button_bg']};
                color: {COLORS['button_text']};
                border: none;
                border-radius: 10px;
                padding: 14px 32px;
            }}
            QPushButton:hover {{
                background-color: {COLORS['button_hover']};
            }}
            QPushButton:pressed {{
                background-color: #E0E0E0;
            }}
            QPushButton:disabled {{
                background-color: #666666;
                color: #999999;
            }}
        """)
        self.refresh_all_btn.clicked.connect(self.refresh_all_requested.emit)

        layout.addLayout(top_row)
        layout.addWidget(self.refresh_all_btn)

    def create_secondary_button(self, text: str) -> QPushButton:
        btn = QPushButton(text)
        btn_font = QFont("Segoe UI", 10)
        btn.setFont(btn_font)
        btn.setCursor(Qt.PointingHandCursor)

        # Compute minimum height using QFontMetrics for DPI-aware sizing
        fm = QFontMetrics(btn_font)
        text_height = fm.height()
        v_padding = 10  # matches stylesheet padding
        border = 1      # matches stylesheet border
        min_height = text_height + (v_padding * 2) + (border * 2)
        btn.setMinimumHeight(min_height)

        btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #FFFFFF;
                border: 1px solid #444444;
                border-radius: 8px;
                padding: 10px 16px;
            }
            QPushButton:hover {
                background-color: #333333;
                border-color: #666666;
            }
            QPushButton:pressed {
                background-color: #444444;
            }
            QPushButton:disabled {
                color: #555555;
                border-color: #333333;
            }
        """)
        return btn

    def set_buttons_enabled(self, enabled: bool):
        self.flush_dns_btn.setEnabled(enabled)
        self.release_renew_btn.setEnabled(enabled)
        self.refresh_ethernet_btn.setEnabled(enabled)
        self.refresh_wireless_btn.setEnabled(enabled)
        self.refresh_all_btn.setEnabled(enabled)


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Network Control")
        # Set window icon
        icon_path = os.path.join(os.path.dirname(__file__), "network_widget.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        # No minimum size - allow free resizing
        self.resize(800, 500)
        self.worker: Optional[ActionWorker] = None
        self.setup_ui()
        self.connect_signals()

    def setup_ui(self):
        central = QWidget()
        central.setStyleSheet("background-color: transparent;")
        self.setCentralWidget(central)

        # Wave background (rendered behind everything)
        self.wave_bg = WaveBackground(central)
        self.wave_bg.lower()

        # Content layout on top of wave
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.top_bar = TopBar()
        self.adapter_sections = AdapterSectionsContainer()
        self.toast = ToastWidget()
        self.bottom_bar = BottomActionBar()

        layout.addWidget(self.top_bar)
        layout.addWidget(self.adapter_sections, 1)
        layout.addWidget(self.toast)
        layout.addWidget(self.bottom_bar)

    def resizeEvent(self, event):
        """Handle window resize to update wave background size."""
        super().resizeEvent(event)
        if hasattr(self, 'wave_bg'):
            self.wave_bg.setGeometry(self.centralWidget().rect())

    def connect_signals(self):
        """Connect all UI signals to action handlers."""
        # Top bar
        self.top_bar.refresh_requested.connect(self.on_refresh_status)

        # Bottom bar actions
        self.bottom_bar.flush_dns_requested.connect(self.on_flush_dns)
        self.bottom_bar.release_renew_requested.connect(self.on_release_renew)
        self.bottom_bar.refresh_ethernet_requested.connect(self.on_refresh_ethernet)
        self.bottom_bar.refresh_wireless_requested.connect(self.on_refresh_wireless)
        self.bottom_bar.refresh_all_requested.connect(self.on_refresh_all)

    def set_ui_enabled(self, enabled: bool):
        """Enable/disable all action buttons."""
        self.top_bar.refresh_btn.setEnabled(enabled)
        self.bottom_bar.set_buttons_enabled(enabled)

    def run_action(self, action_func: Callable, *args):
        """Run an action in a worker thread."""
        self.set_ui_enabled(False)
        self.worker = ActionWorker(action_func, *args)
        self.worker.finished.connect(self.on_action_finished)
        self.worker.start()

    def on_action_finished(self, result: ActionResult):
        """Handle action completion."""
        self.toast.show_message(result.success, result.message)
        self.adapter_sections.load_adapters()
        self.top_bar.update_timestamp()
        self.set_ui_enabled(True)
        self.worker = None

    # Action handlers
    def on_refresh_status(self):
        """Refresh adapter status without running any network actions."""
        self.adapter_sections.load_adapters()
        self.top_bar.update_timestamp()
        self.toast.show_message(True, "Status refreshed")

    def on_flush_dns(self):
        """Flush DNS cache."""
        self.run_action(flush_dns)

    def on_release_renew(self):
        """Release and renew IP for all adapters."""
        self.run_action(release_renew_ip)

    def on_refresh_ethernet(self):
        """Refresh all ethernet adapters."""
        self.run_action(refresh_ethernet)

    def on_refresh_wireless(self):
        """Refresh all wireless adapters."""
        self.run_action(refresh_wireless)

    def on_refresh_all(self):
        """Full network refresh."""
        self.run_action(refresh_all_network)


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
