"""
Module 4: Wave Background Renderer
QPainter-based animated greyscale gradient backdrop with subtle, calming motion.
"""

import math
from typing import List, Tuple
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import QTimer, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QPainter, QRadialGradient, QColor, QBrush
)


class WaveLayer:
    """A single animated gradient layer."""

    def __init__(
        self,
        color1: QColor,
        color2: QColor,
        center_x_ratio: float,
        center_y_ratio: float,
        radius_ratio: float,
        drift_x: float,
        drift_y: float,
        phase_offset: float,
        cycle_seconds: float
    ):
        self.color1 = color1
        self.color2 = color2
        self.center_x_ratio = center_x_ratio
        self.center_y_ratio = center_y_ratio
        self.radius_ratio = radius_ratio
        self.drift_x = drift_x
        self.drift_y = drift_y
        self.phase_offset = phase_offset
        self.cycle_seconds = cycle_seconds

    def get_center(self, width: float, height: float, time_s: float) -> Tuple[float, float]:
        """Calculate current center position based on time."""
        phase = (time_s / self.cycle_seconds + self.phase_offset) * 2 * math.pi

        base_x = width * self.center_x_ratio
        base_y = height * self.center_y_ratio

        offset_x = math.cos(phase) * self.drift_x
        offset_y = math.sin(phase * 0.7) * self.drift_y

        return base_x + offset_x, base_y + offset_y

    def get_radius(self, width: float, height: float) -> float:
        """Calculate gradient radius based on widget size."""
        return max(width, height) * self.radius_ratio


class WaveBackground(QWidget):
    """
    Animated greyscale wave gradient background widget.
    Darker regions drift over a lighter base for a premium futuristic look.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_OpaquePaintEvent)

        self._time = 0.0
        self._frame_interval = 40  # ~25 FPS for smoother motion

        # Greyscale base - lighter gray
        self._base_color = QColor("#1E1E1E")

        # Create greyscale wave layers
        self._layers = self._create_layers()

        # Animation timer
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_timer)
        self._timer.start(self._frame_interval)

    def _create_layers(self) -> List[WaveLayer]:
        """Create greyscale gradient layers with visible contrast."""
        layers = [
            # Large lighter cloud (bottom-left) - visible against dark base
            WaveLayer(
                color1=QColor(70, 70, 75, 140),
                color2=QColor(30, 30, 30, 0),
                center_x_ratio=0.2,
                center_y_ratio=0.8,
                radius_ratio=1.3,
                drift_x=50,
                drift_y=35,
                phase_offset=0.0,
                cycle_seconds=25
            ),
            # Medium lighter cloud (top-right)
            WaveLayer(
                color1=QColor(60, 60, 65, 130),
                color2=QColor(30, 30, 30, 0),
                center_x_ratio=0.8,
                center_y_ratio=0.2,
                radius_ratio=1.1,
                drift_x=45,
                drift_y=50,
                phase_offset=0.33,
                cycle_seconds=20
            ),
            # Bright patch (center) - most visible
            WaveLayer(
                color1=QColor(85, 85, 90, 100),
                color2=QColor(30, 30, 30, 0),
                center_x_ratio=0.5,
                center_y_ratio=0.5,
                radius_ratio=0.9,
                drift_x=40,
                drift_y=40,
                phase_offset=0.5,
                cycle_seconds=30
            ),
            # Lighter accent (bottom-right)
            WaveLayer(
                color1=QColor(55, 55, 60, 120),
                color2=QColor(30, 30, 30, 0),
                center_x_ratio=0.85,
                center_y_ratio=0.85,
                radius_ratio=1.0,
                drift_x=45,
                drift_y=35,
                phase_offset=0.75,
                cycle_seconds=35
            ),
            # Extra movement layer (top-left)
            WaveLayer(
                color1=QColor(65, 65, 70, 110),
                color2=QColor(30, 30, 30, 0),
                center_x_ratio=0.15,
                center_y_ratio=0.15,
                radius_ratio=0.8,
                drift_x=35,
                drift_y=45,
                phase_offset=0.15,
                cycle_seconds=28
            ),
        ]
        return layers

    def _on_timer(self):
        """Timer callback to advance animation."""
        self._time += self._frame_interval / 1000.0
        self.update()

    def paintEvent(self, event):
        """Render the wave background."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        width = self.width()
        height = self.height()
        rect = QRectF(0, 0, width, height)

        # Fill base color
        painter.fillRect(rect, self._base_color)

        # Draw each wave layer
        for layer in self._layers:
            self._draw_layer(painter, layer, width, height)

        painter.end()

    def _draw_layer(self, painter: QPainter, layer: WaveLayer, width: float, height: float):
        """Draw a single gradient layer."""
        cx, cy = layer.get_center(width, height, self._time)
        radius = layer.get_radius(width, height)

        gradient = QRadialGradient(QPointF(cx, cy), radius)
        gradient.setColorAt(0.0, layer.color1)
        gradient.setColorAt(1.0, layer.color2)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(QPointF(cx, cy), radius, radius)

    def set_paused(self, paused: bool):
        """Pause or resume the animation."""
        if paused:
            self._timer.stop()
        else:
            self._timer.start(self._frame_interval)


if __name__ == "__main__":
    import sys
    from PySide6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QLabel

    app = QApplication(sys.argv)

    window = QMainWindow()
    window.setWindowTitle("Wave Background Test")
    window.resize(800, 600)

    central = QWidget()
    window.setCentralWidget(central)

    wave = WaveBackground(central)
    wave.setGeometry(0, 0, 800, 600)
    wave.lower()

    layout = QVBoxLayout(central)
    label = QLabel("Greyscale Wave Background\nDarker regions drift over lighter base")
    label.setStyleSheet("color: white; font-size: 24px; background: transparent;")
    label.setAlignment(Qt.AlignCenter)
    layout.addWidget(label)

    def on_resize(event):
        wave.setGeometry(0, 0, central.width(), central.height())
    central.resizeEvent = on_resize

    window.show()
    sys.exit(app.exec())
