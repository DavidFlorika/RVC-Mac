"""Custom controls and palette for the RVC Mac window."""
import math
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QSize, Signal
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider,
                               QVBoxLayout, QWidget)

STYLE = """
QWidget { color: #f3f2fa; font-size: 14px; }
QMainWindow { background: #13141c; }
QFrame#panel { background: #1e202c; border-radius: 16px; border: 1px solid #303241; }
QLabel#brand { font-size: 23px; font-weight: 700; }
QLabel#heading { font-size: 19px; font-weight: 600; }
QLabel#small { color: #a6aabd; font-size: 13px; }
QLabel#value { color: #8ce8d5; font-weight: 600; font-size: 13px; }
QLabel#warning { color: #ffc099; font-size: 13px; }
QPushButton, QComboBox, QSpinBox {
    background: #2b2e3d; border: 1px solid #404455; border-radius: 8px;
    padding: 8px 11px; min-height: 19px;
}
QComboBox, QSpinBox { background: #171923; }
QPushButton:hover, QComboBox:hover, QSpinBox:hover { border-color: #9990d9; }
QPushButton:pressed { background: #3b4051; }
QPushButton:focus, QComboBox:focus, QSpinBox:focus { border-color: #8de6d6; }
QPushButton#picker { text-align: left; background: #171923; }
QPushButton#segment { background: transparent; border: 0; color: #a9adc3; font-weight: 600; }
QPushButton#segment:checked { background: #383b50; color: white; }
QPushButton#segment:hover { color: white; }
QFrame#track { background: #151720; border-radius: 10px; }
QPushButton#primary, QPushButton#stop {
    background: #87ebd5; color: #0d2827; font-weight: 700; font-size: 15px;
    padding: 12px 22px; border: none; border-radius: 11px;
}
QPushButton#primary:hover { background: #a2f5e3; }
QPushButton#stop { background: #ffa79a; color: #3f191b; }
QPushButton:disabled, QComboBox:disabled, QSpinBox:disabled, QLabel:disabled { color: #777b92; }
QPushButton#primary:disabled, QPushButton#stop:disabled { background: #323648; color: #a9adc3; }
QComboBox QAbstractItemView { background: #272938; selection-background-color: #474969; padding: 3px; }
QComboBox::drop-down { border: none; width: 24px; }
QSlider::groove:horizontal { height: 5px; border-radius: 2px; background: #3b3d50; }
QSlider::sub-page:horizontal { border-radius: 2px; background: #ab9cfb; }
QSlider::sub-page:horizontal:disabled { background: #494c5e; }
QSlider::handle:horizontal { margin: -6px 0; width: 17px; border-radius: 8px; background: #f1efff; }
QSlider::handle:horizontal:disabled { background: #6a6e80; }
QSlider::handle:horizontal:hover { background: #87ebd5; }
QProgressBar { border: 0; background: #343747; border-radius: 3px; }
QProgressBar::chunk { background: #87ebd5; border-radius: 3px; }
QToolTip { background: #303344; color: white; padding: 5px; }
"""

PATHS = {
    "wave": "M2 10v4 M5.3 7v10 M8.6 3v18 M12 8v8 M15.4 5v14 M18.7 8v8 M22 10v4",
    "mic": "M9 5a3 3 0 0 1 6 0v6a3 3 0 1 1-6 0z M5 10v1a7 7 0 0 0 14 0v-1 M12 18v4 M9 22h6",
    "file": "M6 2h8l5 5v15H5V2z M14 2v6h5 M8 15v2 M11 13v6 M14 14v4 M17 15v2",
    "folder": "M2 6a2 2 0 0 1 2-2h5l3 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2z M2 10h20",
    "chip": "M5 5h14v14H5z M9 9h6v6H9z M9 2v3 M15 2v3 M9 19v3 M15 19v3 M2 9h3 M2 15h3 M19 9h3 M19 15h3",
    "headphones": "M3 17v-5a9 9 0 0 1 18 0v5 M3 13h4v8H5a2 2 0 0 1-2-2z M21 13h-4v8h2a2 2 0 0 0 2-2z",
}


def icon(name, color="#bcb4fb"):
    renderer = QSvgRenderer(f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">'
                            f'<path d="{PATHS[name]}" fill="none" stroke="{color}" stroke-width="1.9" '
                            'stroke-linejoin="round" stroke-linecap="round"/></svg>'.encode())
    pixmap = QPixmap(96, 96)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    return widget


def row(*items, spacing=10):
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return layout


class Picker(QPushButton):
    def __init__(self, ui, placeholder):
        super().__init__()
        self.setObjectName("picker")
        self.setIcon(icon("folder"))
        self.setIconSize(QSize(18, 18))
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.path = None
        ui.bind(self.set_placeholder, placeholder)

    def set_placeholder(self, text):
        self.placeholder = text
        self.setAccessibleName(text)
        self.select(self.path)

    def select(self, path):
        self.path = Path(path) if path else None
        self.setToolTip(str(self.path) if path else self.placeholder)
        self._elide()

    def _elide(self):
        text = self.path.name if self.path else self.placeholder
        self.setText("  " + self.fontMetrics().elidedText(text, Qt.ElideMiddle, max(10, self.width()-60)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()


class Control(QWidget):
    changed = Signal()

    def __init__(self, ui, title, low, high, initial, unit):
        super().__init__()
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(low, high)
        self.slider.setValue(initial)
        ui.bind(self.slider.setAccessibleName, title)
        self.slider.setMinimumHeight(20)
        self.readout = label("", "value")
        self.ui = ui
        self.unit = unit
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        caption = label("")
        ui.bind(caption.setText, title)
        layout.addLayout(row(caption, None, self.readout))
        layout.addWidget(self.slider)
        self.slider.valueChanged.connect(self.update_text)
        self.update_text()

    def value(self):
        return self.slider.value()

    def update_text(self):
        sign = "+" if self.slider.minimum() < 0 < self.value() else ""
        self.ui.bind(self.readout.setText, lambda tr: f"{sign}{self.value()}{tr(self.unit)}")
        self.changed.emit()


class Meter(QWidget):
    def __init__(self, ui, name):
        super().__init__()
        self.setFixedHeight(24)
        self.peak = 0
        ui.bind(self.set_name, name)

    def set_name(self, name):
        self.name = name
        self.setAccessibleName(name)
        self.update()

    def set_level(self, peak):
        self.peak = peak
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        db = 20 * math.log10(max(1e-4, self.peak))
        painter.setPen(QColor("#bfc2d6"))
        painter.drawText(self.rect(), Qt.AlignVCenter | Qt.AlignLeft, self.name)
        text = f"{db:.0f} dB" if db > -60 else "−∞ dB"
        painter.drawText(self.rect(), Qt.AlignVCenter | Qt.AlignRight, text)
        painter.setPen(Qt.NoPen)
        width = (self.width() - 123) / 32
        for n in range(32):
            color = "#77dfc8" if n < 26 else ("#fbc87b" if n < 30 else "#ff9189")
            painter.setBrush(QColor(color if n < 32 * (db + 60) / 60 else "#383b50"))
            painter.drawRoundedRect(QRectF(61 + n*width, 6, width-2, 12), 1.3, 1.3)
        painter.end()


class Waveform(QWidget):
    def __init__(self, ui):
        super().__init__()
        self.peaks = []
        self.setMinimumHeight(110)
        ui.bind(self.set_hint, "Drop an audio file here")

    def set_hint(self, text):
        self.hint = text
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        w, h = self.width(), self.height()
        p.setBrush(QColor("#171923"))
        p.drawRoundedRect(self.rect(), 12, 12)
        if not len(self.peaks):
            icon("file").paint(p, w//2-20, h//2-38, 40, 40)
            p.setPen(QColor("#cdccde"))
            p.drawText(self.rect().translated(0, 26), Qt.AlignCenter, self.hint)
        else:
            gradient = QLinearGradient(0, 0, w, 0)
            gradient.setColorAt(0, QColor("#b19dff"))
            gradient.setColorAt(1, QColor("#76e7d1"))
            p.setBrush(gradient)
            step = (w-30)/len(self.peaks)
            for i, value in enumerate(self.peaks):
                height = max(2, value * (h-32))
                p.drawRoundedRect(QRectF(15+i*step, (h-height)/2, step*0.65, height), 1, 1)
        p.end()
