"""
Interactive canvas for drawing automaton state diagrams.
Supports drag, pan, zoom, right-click connect, double-click add.
"""

import math
from collections import defaultdict

from PySide6.QtWidgets import QWidget, QSizePolicy
from PySide6.QtCore import Qt, Signal, QPointF, QRectF
from PySide6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QPolygonF,
    QRadialGradient, QPainterPath,
)

from constants import R, ARROW


class StateCanvas(QWidget):
    state_moved = Signal()
    request_add_state = Signal(float, float)
    request_connect = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(460, 340)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.StrongFocus)

        self.states = {}
        self.start_state = None
        self.accept_states = set()
        self.transition_data = []
        self.highlighted = set()
        self.selected = None
        self._hover = None

        self._drag = None
        self._drag_off = QPointF()
        self._zoom = 1.0
        self._pan = QPointF(0, 0)
        self._panning = False
        self._pan_start = QPointF()
        self._connect_from = None
        self._connect_pt = None

    # ── coordinate helpers ───────────────────────────────────
    def _from_screen(self, sx, sy):
        return sx / self._zoom - self._pan.x(), sy / self._zoom - self._pan.y()

    # ── painting ─────────────────────────────────────────────
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#1e1e2e"))
        p.save()
        p.scale(self._zoom, self._zoom)
        p.translate(self._pan.x(), self._pan.y())

        self._draw_grid(p)
        self._draw_start_arrow(p)
        self._draw_all_trans(p)

        for name in self.states:
            self._draw_state(p, name)

        if self._connect_from and self._connect_pt and self._connect_from in self.states:
            s = self.states[self._connect_from]
            p.setPen(QPen(QColor("#f9e2af"), 2, Qt.DashLine))
            p.drawLine(QPointF(s.x, s.y), self._connect_pt)

        p.restore()

        p.setPen(QColor("#6c7086"))
        font = p.font()
        font.setPixelSize(10)
        p.setFont(font)
        p.drawText(8, self.height() - 6, f"Zoom {self._zoom:.0%}")
        p.end()

    def _draw_grid(self, p):
        pen = QPen(QColor("#313244"), 0.5)
        pen.setCosmetic(True)
        p.setPen(pen)
        w = self.width() / self._zoom
        h = self.height() / self._zoom
        ox = -self._pan.x()
        oy = -self._pan.y()
        step = 50
        x = int(ox // step) * step
        while x < ox + w + step:
            p.drawLine(QPointF(x, oy), QPointF(x, oy + h))
            x += step
        y = int(oy // step) * step
        while y < oy + h + step:
            p.drawLine(QPointF(ox, y), QPointF(ox + w, y))
            y += step

    def _draw_start_arrow(self, p):
        if not self.start_state or self.start_state not in self.states:
            return
        s = self.states[self.start_state]
        sx2, sy2 = s.x - R - 30, s.y
        ex2, ey2 = s.x - R, s.y
        p.setPen(QPen(QColor("#a6e3a1"), 2.5))
        p.drawLine(QPointF(sx2, sy2), QPointF(ex2, ey2))
        _arrowhead(p, sx2, sy2, ex2, ey2, QColor("#a6e3a1"))
        font = p.font()
        font.setPixelSize(11)
        font.setBold(False)
        p.setFont(font)
        p.setPen(QColor("#a6e3a1"))
        p.drawText(QPointF(sx2 - 2, sy2 - 10), "start")

    def _draw_state(self, p, name):
        s = self.states[name]
        is_hl = name in self.highlighted
        is_sel = name == self.selected
        is_hov = name == self._hover

        if is_hl:
            fill, outline = QColor("#f38ba8"), QColor("#fab387")
        elif name == self.start_state:
            fill, outline = QColor("#a6e3a1"), QColor("#40a02b")
        else:
            fill, outline = QColor("#89b4fa"), QColor("#1e66f5")

        if is_hl:
            g = QRadialGradient(s.x, s.y, R * 2)
            g.setColorAt(0, QColor(243, 139, 168, 100))
            g.setColorAt(1, QColor(243, 139, 168, 0))
            p.setBrush(g)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(s.x, s.y), R * 2, R * 2)
        elif is_hov:
            g = QRadialGradient(s.x, s.y, R * 1.6)
            g.setColorAt(0, QColor(137, 180, 250, 50))
            g.setColorAt(1, QColor(137, 180, 250, 0))
            p.setBrush(g)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(s.x, s.y), R * 1.6, R * 1.6)

        pw = 3.0 if is_sel else (2.5 if is_hov else 2.0)
        p.setBrush(fill)
        p.setPen(QPen(outline, pw))
        p.drawEllipse(QPointF(s.x, s.y), R, R)

        if name in self.accept_states:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#f9e2af"), 2))
            p.drawEllipse(QPointF(s.x, s.y), R - 5, R - 5)

        p.setPen(QColor("#1e1e2e"))
        font = p.font()
        font.setPixelSize(13)
        font.setBold(True)
        p.setFont(font)
        p.drawText(QRectF(s.x - R, s.y - R, 2 * R, 2 * R), Qt.AlignCenter, name)

    # ── transition drawing ───────────────────────────────────
    def _draw_all_trans(self, p):
        groups = defaultdict(list)
        for fr, to, lbl in self.transition_data:
            groups[(fr, to)].append(lbl)
        drawn_curved = set()
        for (fr, to), labels in groups.items():
            if fr not in self.states or to not in self.states:
                continue
            lbl = ", ".join(labels)
            if fr == to:
                self._draw_self_loop(p, fr, lbl)
            else:
                has_rev = (to, fr) in groups
                curve = 0
                if has_rev:
                    pair = tuple(sorted([fr, to]))
                    if pair in drawn_curved:
                        curve = -1
                    else:
                        curve = 1
                        drawn_curved.add(pair)
                self._draw_arrow_trans(p, fr, to, lbl, curve)

    def _draw_self_loop(self, p, name, label):
        s = self.states[name]
        p.setPen(QPen(QColor("#bac2de"), 2))
        path = QPainterPath()
        path.moveTo(s.x - 14, s.y - R)
        path.cubicTo(s.x - 38, s.y - R - 52, s.x + 38, s.y - R - 52, s.x + 14, s.y - R)
        p.drawPath(path)
        _arrowhead(p, s.x + 38, s.y - R - 52, s.x + 14, s.y - R, QColor("#bac2de"), 8)
        p.setPen(QColor("#f9e2af"))
        font = p.font()
        font.setPixelSize(11)
        font.setBold(False)
        p.setFont(font)
        p.drawText(QPointF(s.x - 14, s.y - R - 44), label)

    def _draw_arrow_trans(self, p, fr, to, label, curve=0):
        s1, s2 = self.states[fr], self.states[to]
        dx, dy = s2.x - s1.x, s2.y - s1.y
        d = math.hypot(dx, dy)
        if d < 1:
            return
        ux, uy = dx / d, dy / d
        px, py = -uy, ux
        cf = curve * 15
        sx = s1.x + ux * R + px * cf
        sy = s1.y + uy * R + py * cf
        ex = s2.x - ux * R + px * cf
        ey = s2.y - uy * R + py * cf
        p.setPen(QPen(QColor("#bac2de"), 2))
        if curve != 0:
            cpx = (sx + ex) / 2 + px * abs(curve) * 28
            cpy = (sy + ey) / 2 + py * abs(curve) * 28
            path = QPainterPath()
            path.moveTo(sx, sy)
            path.quadTo(cpx, cpy, ex, ey)
            p.drawPath(path)
            _arrowhead(p, cpx, cpy, ex, ey, QColor("#bac2de"))
            lx = (sx + ex) / 2 + px * (abs(curve) * 12 + 14)
            ly = (sy + ey) / 2 + py * (abs(curve) * 12 + 14)
        else:
            p.drawLine(QPointF(sx, sy), QPointF(ex, ey))
            _arrowhead(p, sx, sy, ex, ey, QColor("#bac2de"))
            lx = (sx + ex) / 2 + px * 14
            ly = (sy + ey) / 2 + py * 14
        p.setPen(QColor("#f9e2af"))
        font = p.font()
        font.setPixelSize(11)
        font.setBold(False)
        p.setFont(font)
        p.drawText(QPointF(lx - 10, ly + 4), label)

    # ── hit testing ──────────────────────────────────────────
    def _hit(self, pos):
        wx, wy = self._from_screen(pos.x(), pos.y())
        for n, s in self.states.items():
            if math.hypot(wx - s.x, wy - s.y) <= R:
                return n
        return None

    # ── mouse events ─────────────────────────────────────────
    def mousePressEvent(self, e):
        hit = self._hit(e.position())
        if e.button() == Qt.LeftButton:
            self.selected = hit
            if hit:
                self._drag = hit
                s = self.states[hit]
                wx, wy = self._from_screen(e.position().x(), e.position().y())
                self._drag_off = QPointF(wx - s.x, wy - s.y)
            else:
                self._connect_from = None
            self.update()
        elif e.button() == Qt.MiddleButton:
            self._panning = True
            self._pan_start = e.position()
        elif e.button() == Qt.RightButton:
            if hit:
                self._connect_from = hit
                self._connect_pt = None

    def mouseMoveEvent(self, e):
        if self._drag and self._drag in self.states:
            wx, wy = self._from_screen(e.position().x(), e.position().y())
            s = self.states[self._drag]
            s.x = wx - self._drag_off.x()
            s.y = wy - self._drag_off.y()
            self.update()
            self.state_moved.emit()
        elif self._panning:
            delta = e.position() - self._pan_start
            self._pan += QPointF(delta.x() / self._zoom, delta.y() / self._zoom)
            self._pan_start = e.position()
            self.update()
        else:
            hit = self._hit(e.position())
            if hit != self._hover:
                self._hover = hit
                self.update()
        if self._connect_from:
            wx, wy = self._from_screen(e.position().x(), e.position().y())
            self._connect_pt = QPointF(wx, wy)
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = None
        elif e.button() == Qt.MiddleButton:
            self._panning = False
        elif e.button() == Qt.RightButton:
            if self._connect_from:
                hit = self._hit(e.position())
                if hit and hit != self._connect_from:
                    self.request_connect.emit(self._connect_from, hit)
                self._connect_from = None
                self._connect_pt = None
                self.update()

    def mouseDoubleClickEvent(self, e):
        hit = self._hit(e.position())
        if not hit:
            wx, wy = self._from_screen(e.position().x(), e.position().y())
            self.request_add_state.emit(wx, wy)

    def wheelEvent(self, e):
        f = 1.12 if e.angleDelta().y() > 0 else 1.0 / 1.12
        self._zoom = max(0.15, min(6.0, self._zoom * f))
        self.update()


# ── module-level helper ──────────────────────────────────────
def _arrowhead(p, x1, y1, x2, y2, color, sz=ARROW):
    dx, dy = x2 - x1, y2 - y1
    d = math.hypot(dx, dy)
    if d < 0.01:
        return
    ux, uy = dx / d, dy / d
    px, py = -uy, ux
    pts = [
        QPointF(x2, y2),
        QPointF(x2 - ux * sz + px * sz * 0.4, y2 - uy * sz + py * sz * 0.4),
        QPointF(x2 - ux * sz - px * sz * 0.4, y2 - uy * sz - py * sz * 0.4),
    ]
    p.setBrush(color)
    p.setPen(Qt.NoPen)
    p.drawPolygon(QPolygonF(pts))