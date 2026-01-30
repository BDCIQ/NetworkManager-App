"""
Module 8: Animated Glow Border Card
Premium circular card widget with animated glowing border that travels clockwise.
"""

import math
from PySide6.QtWidgets import QFrame, QWidget
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF
from PySide6.QtGui import (
    QPainter, QPen, QColor, QRadialGradient, QBrush
)


class GlowBorderMixin:
    """
    Mixin that adds animated glowing border effect to a circular widget.
    The glow travels clockwise around the perimeter with a bright leading point
    that fades to a dimmer trailing edge.
    """

    def init_glow(self, glow_color: QColor, cycle_ms: int = 3000):
        """Initialize the glow animation."""
        self._glow_color = glow_color
        self._glow_position = 0.0  # 0.0 to 1.0, position around perimeter
        self._glow_cycle_ms = cycle_ms
        self._glow_frame_interval = 30  # ~33 FPS
        self._glow_enabled = True

        self._glow_timer = QTimer()
        self._glow_timer.timeout.connect(self._advance_glow)
        self._glow_timer.start(self._glow_frame_interval)

    def set_glow_color(self, color: QColor):
        """Update the glow color."""
        self._glow_color = color
        self.update()

    def set_glow_enabled(self, enabled: bool):
        """Enable or disable the glow animation."""
        self._glow_enabled = enabled
        if enabled:
            self._glow_timer.start(self._glow_frame_interval)
        else:
            self._glow_timer.stop()
        self.update()

    def _advance_glow(self):
        """Advance the glow position."""
        increment = self._glow_frame_interval / self._glow_cycle_ms
        self._glow_position = (self._glow_position + increment) % 1.0
        self.update()

    def _get_circle_point(self, t: float, center: QPointF, radius: float) -> QPointF:
        """
        Get a point on a circle's perimeter.
        t: 0.0 to 1.0, traveling clockwise from top (12 o'clock position).
        """
        # Convert t to angle (clockwise from top)
        # Top is -90 degrees (or 270), going clockwise
        angle = 2 * math.pi * t - math.pi / 2

        x = center.x() + radius * math.cos(angle)
        y = center.y() + radius * math.sin(angle)

        return QPointF(x, y)

    def _draw_circular_glow_border(self, painter: QPainter, center: QPointF, radius: float):
        """Draw the animated glowing border around a circle."""
        if not self._glow_enabled:
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)

        # Glow parameters
        glow_spread = 18  # How far the glow extends
        trail_length = 0.4  # How much of perimeter the trail covers (0.0-1.0)
        num_segments = 50  # Number of segments to draw for smooth gradient

        # Draw the glow trail
        for i in range(num_segments):
            # Calculate position along trail (0 = leading edge, 1 = trailing edge)
            seg_offset = (i / num_segments) * trail_length
            t = (self._glow_position - seg_offset) % 1.0

            # Intensity falls off along trail
            intensity = 1.0 - (i / num_segments)
            intensity = intensity ** 1.5  # Ease out for smoother falloff

            # Get point on circle perimeter
            point = self._get_circle_point(t, center, radius)

            # Glow size varies - larger at front, smaller at back
            glow_size = glow_spread * (0.3 + 0.7 * intensity)

            # Create radial gradient for this glow point
            gradient = QRadialGradient(point, glow_size)

            # Color with varying alpha
            alpha = int(200 * intensity)
            glow_col = QColor(self._glow_color)
            glow_col.setAlpha(alpha)

            gradient.setColorAt(0.0, glow_col)
            gradient.setColorAt(0.5, QColor(glow_col.red(), glow_col.green(), glow_col.blue(), alpha // 3))
            gradient.setColorAt(1.0, QColor(0, 0, 0, 0))

            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(gradient))
            painter.drawEllipse(point, glow_size, glow_size)

        # Draw a subtle static border glow (always visible, lower intensity)
        pen = QPen(QColor(self._glow_color.red(), self._glow_color.green(),
                         self._glow_color.blue(), 50))
        pen.setWidth(2)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(center, radius, radius)

        painter.restore()


class GlowCard(QFrame, GlowBorderMixin):
    """
    A circular card widget with animated glowing border.
    White background with black text, status-colored animated glow.
    """

    # Status colors
    STATUS_COLORS = {
        "excellent": QColor("#2ECC71"),
        "degraded": QColor("#F1C40F"),
        "poor": QColor("#E74C3C"),
        "disconnected": QColor("#7F8C8D"),
        "disabled": QColor("#555555"),
    }

    def __init__(self, status: str = "excellent", parent=None):
        super().__init__(parent)
        self._status = status

        # Get color for status
        glow_color = self.STATUS_COLORS.get(status, self.STATUS_COLORS["disconnected"])

        # Initialize glow animation
        self.init_glow(glow_color, cycle_ms=3000)

        # Make background transparent (we paint it ourselves)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")

    def set_status(self, status: str):
        """Update the card status and glow color."""
        self._status = status
        glow_color = self.STATUS_COLORS.get(status, self.STATUS_COLORS["disconnected"])
        self.set_glow_color(glow_color)

    def paintEvent(self, event):
        """Custom paint to draw circular glow and card."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Calculate circle geometry
        # Leave margin for glow effect
        margin = 12
        available = min(self.width(), self.height()) - margin * 2
        radius = available / 2
        center = QPointF(self.width() / 2, self.height() / 2)

        # Draw the animated glow border
        self._draw_circular_glow_border(painter, center, radius)

        # Draw the circular card background
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(center, radius, radius)

        painter.end()


if __name__ == "__main__":
    # Test the circular glow card
    import sys
    from PySide6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout,
        QHBoxLayout, QLabel
    )
    from PySide6.QtGui import QFont

    app = QApplication(sys.argv)

    window = QMainWindow()
    window.setWindowTitle("Circular Glow Card Test")
    window.resize(900, 300)

    central = QWidget()
    central.setStyleSheet("background-color: #1E1E1E;")
    window.setCentralWidget(central)

    layout = QHBoxLayout(central)
    layout.setSpacing(20)
    layout.setContentsMargins(30, 30, 30, 30)

    # Create cards with different statuses
    for status in ["excellent", "degraded", "poor", "disconnected", "disabled"]:
        card = GlowCard(status)
        card.setFixedSize(150, 150)

        # Add content to card
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 30, 30, 30)

        label = QLabel(status.capitalize())
        label.setFont(QFont("Segoe UI", 9, QFont.Bold))
        label.setStyleSheet("color: #1A1A1A; background: transparent;")
        label.setAlignment(Qt.AlignCenter)
        label.setWordWrap(True)
        card_layout.addWidget(label, alignment=Qt.AlignCenter)

        layout.addWidget(card)

    window.show()
    sys.exit(app.exec())
