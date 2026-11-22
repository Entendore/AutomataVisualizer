"""
Visual tape strip used by 2DFA, 2QFA, and TM simulations.
"""

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QPen, QColor


class TapeWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.cells = []
        self.head = -1
        self.cw = 34
        self.ch = 34
        self.setFixedHeight(56)
        self.setMinimumWidth(200)

    def set_tape(self, cells, head=-1):
        self.cells = list(cells)
        self.head = head
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#181825"))
        if not self.cells:
            p.setPen(QColor("#6c7086"))
            font = p.font()
            font.setPixelSize(12)
            p.setFont(font)
            p.drawText(self.rect(), Qt.AlignCenter, "No tape")
            p.end()
            return
        n = len(self.cells)
        tw = n * self.cw
        ox = max(4, (self.width() - tw) // 2)
        oy = (self.height() - self.ch) // 2
        for i, c in enumerate(self.cells):
            x = ox + i * self.cw
            rect = QRectF(x, oy, self.cw, self.ch)
            if i == self.head:
                p.setBrush(QColor("#f38ba8"))
                p.setPen(QPen(QColor("#fab387"), 2))
            else:
                p.setBrush(QColor("#313244"))
                p.setPen(QPen(QColor("#585b70"), 1))
            p.drawRoundedRect(rect, 4, 4)
            p.setPen(QColor("#cdd6f4") if i != self.head else QColor("#1e1e2e"))
            font = p.font()
            font.setPixelSize(13)
            font.setBold(True)
            p.setFont(font)
            p.drawText(rect, Qt.AlignCenter, str(c))
        if 0 <= self.head < n:
            hx = ox + self.head * self.cw + self.cw // 2
            p.setPen(QPen(QColor("#f38ba8"), 2))
            p.drawLine(QPointF(hx, oy - 2), QPointF(hx, oy - 10))
            p.drawLine(QPointF(hx - 5, oy - 6), QPointF(hx, oy - 2))
            p.drawLine(QPointF(hx + 5, oy - 6), QPointF(hx, oy - 2))
        p.end()