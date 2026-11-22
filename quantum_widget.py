"""
Bar-chart display of quantum amplitudes and probabilities.
"""

import math
import cmath

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor


class QuantumWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.amplitudes = {}
        self.setFixedHeight(130)
        self.setMinimumWidth(200)

    def set_amplitudes(self, amps):
        self.amplitudes = dict(amps)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#181825"))
        if not self.amplitudes:
            p.setPen(QColor("#6c7086"))
            font = p.font()
            font.setPixelSize(12)
            p.setFont(font)
            p.drawText(self.rect(), Qt.AlignCenter, "Quantum State")
            p.end()
            return
        y = 6
        font = p.font()
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor("#cba6f7"))
        font.setBold(True)
        p.setFont(font)
        p.drawText(8, y + 12, "⚛ Quantum Amplitudes")
        font.setBold(False)
        p.setFont(font)
        y += 20
        max_bar = max(self.width() - 270, 60)
        for name, amp in self.amplitudes.items():
            prob = abs(amp) ** 2
            phase = cmath.phase(amp) if abs(amp) > 1e-10 else 0
            hue = int((phase / (2 * math.pi)) * 360) % 360 if abs(amp) > 1e-6 else 0
            bar_color = QColor.fromHsv(max(0, min(359, hue)), 180, 220)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#313244"))
            p.drawRoundedRect(QRectF(220, y, max_bar, 16), 3, 3)
            bw = min(prob * max_bar, max_bar)
            p.setBrush(bar_color)
            p.drawRoundedRect(QRectF(220, y, max(bw, 0), 16), 3, 3)
            p.setPen(QColor("#cdd6f4"))
            rs = f"{amp.real:+.3f}" if abs(amp.real) > 1e-6 else "+0"
            ims = f"{amp.imag:+.3f}i" if abs(amp.imag) > 1e-6 else ""
            p.drawText(8, y + 13, f"|{name}\u27E9 {rs}{ims}  P={prob:.4f}")
            y += 20
            if y > self.height() - 8:
                break
        p.end()