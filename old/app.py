#!/usr/bin/env python3
"""
Automata Theory Visualizer — DFA · NFA · 2DFA · QFA · 2QFA · TM
Complete PySide6 application with interactive diagrams, step-by-step
simulation, animation, save/load, export, zoom/pan canvas.
"""
import sys
import math
import cmath
import json
from collections import defaultdict

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTabWidget, QGroupBox, QLabel, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QListWidget, QListWidgetItem,
    QComboBox, QSlider, QMenu, QFileDialog, QMessageBox, QInputDialog,
    QSizePolicy, QHeaderView,
)
from PySide6.QtCore import Qt, Signal, QTimer, QPointF, QRectF
from PySide6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QPalette, QPolygonF,
    QRadialGradient, QPainterPath, QKeySequence, QShortcut, QPixmap,
)

# ═══════════════════════════════════════════════════════════════
#  Constants
# ═══════════════════════════════════════════════════════════════
R = 28
ARROW = 10
BLANK = "☐"

CAT_META = {
    "DFA":  ("#f38ba8", "🔴", "Deterministic FA — one transition per (state, symbol). Accepts regular languages."),
    "NFA":  ("#fab387", "🟠", "Nondeterministic FA — multiple transitions + ε allowed. Accepts regular languages."),
    "2DFA": ("#f9e2af", "🟡", "Two-Way DFA — head moves L/R on read-only tape. Accepts regular languages."),
    "QFA":  ("#cba6f7", "🟣", "Quantum FA — superposition with complex amplitudes, measure-per-symbol."),
    "2QFA": ("#89b4fa", "🔵", "Two-Way QFA — quantum superposition + two-way head movement."),
    "TM":   ("#a6e3a1", "🟢", "Turing Machine — read/write on unlimited tape. Accepts r.e. languages."),
}


def parse_amp(s):
    s = s.strip().replace("i", "j").replace("I", "j").replace("√2", "1.4142")
    if "/" in s:
        parts = s.split("/")
        if len(parts) == 2:
            try:
                return complex(float(parts[0]) / float(parts[1]))
            except Exception:
                pass
    try:
        return complex(s)
    except Exception:
        return 1.0 + 0j


class AState:
    def __init__(self, name, x=0.0, y=0.0):
        self.name = name
        self.x = float(x)
        self.y = float(y)


# ═══════════════════════════════════════════════════════════════
#  StateCanvas
# ═══════════════════════════════════════════════════════════════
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

    def _from_screen(self, sx, sy):
        return sx / self._zoom - self._pan.x(), sy / self._zoom - self._pan.y()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#1e1e2e"))
        p.save()
        p.scale(self._zoom, self._zoom)
        p.translate(self._pan.x(), self._pan.y())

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

        if self.start_state and self.start_state in self.states:
            s = self.states[self.start_state]
            sx2 = s.x - R - 30
            sy2 = s.y
            ex2 = s.x - R
            ey2 = s.y
            p.setPen(QPen(QColor("#a6e3a1"), 2.5))
            p.drawLine(QPointF(sx2, sy2), QPointF(ex2, ey2))
            self._arrowhead(p, sx2, sy2, ex2, ey2, QColor("#a6e3a1"))
            font = p.font()
            font.setPixelSize(11)
            font.setBold(False)
            p.setFont(font)
            p.setPen(QColor("#a6e3a1"))
            p.drawText(QPointF(sx2 - 2, sy2 - 10), "start")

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
        self._arrowhead(p, s.x + 38, s.y - R - 52, s.x + 14, s.y - R, QColor("#bac2de"), 8)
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
            self._arrowhead(p, cpx, cpy, ex, ey, QColor("#bac2de"))
            lx = (sx + ex) / 2 + px * (abs(curve) * 12 + 14)
            ly = (sy + ey) / 2 + py * (abs(curve) * 12 + 14)
        else:
            p.drawLine(QPointF(sx, sy), QPointF(ex, ey))
            self._arrowhead(p, sx, sy, ex, ey, QColor("#bac2de"))
            lx = (sx + ex) / 2 + px * 14
            ly = (sy + ey) / 2 + py * 14
        p.setPen(QColor("#f9e2af"))
        font = p.font()
        font.setPixelSize(11)
        font.setBold(False)
        p.setFont(font)
        p.drawText(QPointF(lx - 10, ly + 4), label)

    @staticmethod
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

    def _hit(self, pos):
        wx, wy = self._from_screen(pos.x(), pos.y())
        for n, s in self.states.items():
            if math.hypot(wx - s.x, wy - s.y) <= R:
                return n
        return None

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


# ═══════════════════════════════════════════════════════════════
#  TapeWidget
# ═══════════════════════════════════════════════════════════════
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


# ═══════════════════════════════════════════════════════════════
#  QuantumWidget
# ═══════════════════════════════════════════════════════════════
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


# ═══════════════════════════════════════════════════════════════
#  AutomatonTab
# ═══════════════════════════════════════════════════════════════
class AutomatonTab(QWidget):
    COLS = {
        "DFA":  ["From", "Symbol", "To"],
        "NFA":  ["From", "Symbol", "To"],
        "2DFA": ["From", "Symbol", "To", "Dir"],
        "QFA":  ["From", "Symbol", "To", "Amplitude"],
        "2QFA": ["From", "Symbol", "To", "Dir", "Ampl"],
        "TM":   ["From", "Read", "To", "Write", "Dir"],
    }
    HAS_TAPE = {"2DFA", "2QFA", "TM"}
    HAS_Q = {"QFA", "2QFA"}

    def __init__(self, atype, parent=None):
        super().__init__(parent)
        self.atype = atype
        self.cols = self.COLS[atype]
        self.states = {}
        self.start_state = None
        self.accept_states = set()
        self.reject_states = set()
        self.nonhalting_states = set()
        self.sim_path = []
        self.sim_step = 0
        self._sim_ok = False
        self._sim_msg = ""
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._step)
        self._anim_speed = 500
        # ── FIX: mark UI not ready until _build_ui finishes ──
        self._ui_ready = False
        self._build_ui()
        self._ui_ready = True
        self._load_example(0)

    # ── UI construction ──────────────────────────────────────
    def _build_ui(self):
        main = QVBoxLayout(self)
        main.setSpacing(4)
        splitter = QSplitter(Qt.Horizontal)

        self.canvas = StateCanvas()
        self.canvas.state_moved.connect(self._rebuild_transitions)
        self.canvas.request_add_state.connect(self._canvas_add_state)
        self.canvas.request_connect.connect(self._canvas_connect)
        splitter.addWidget(self.canvas)

        rp = QWidget()
        rl = QVBoxLayout(rp)
        rl.setSpacing(4)
        rl.setContentsMargins(4, 4, 4, 4)

        hl0 = QHBoxLayout()
        hl0.addWidget(QLabel("Example:"))
        self.example_cb = QComboBox()
        # ── FIX: block signals so adding items doesn't trigger _load_example ──
        self.example_cb.blockSignals(True)
        self._populate_examples()
        self.example_cb.blockSignals(False)
        # now safe to connect
        self.example_cb.currentIndexChanged.connect(self._load_example)
        hl0.addWidget(self.example_cb)
        rl.addLayout(hl0)

        sg = QGroupBox("States")
        sgl = QVBoxLayout()
        hl = QHBoxLayout()
        self.sn_edit = QLineEdit()
        self.sn_edit.setPlaceholderText("Name")
        self.sn_edit.setMaximumWidth(90)
        self.sn_edit.returnPressed.connect(self._add_state)
        hl.addWidget(self.sn_edit)
        ba = QPushButton("➕")
        ba.setToolTip("Add state")
        ba.clicked.connect(self._add_state)
        hl.addWidget(ba)
        br = QPushButton("➖")
        br.setToolTip("Remove selected")
        br.clicked.connect(self._del_state)
        hl.addWidget(br)
        sgl.addLayout(hl)
        self.slist = QListWidget()
        self.slist.setMaximumHeight(95)
        self.slist.setContextMenuPolicy(Qt.CustomContextMenu)
        self.slist.customContextMenuRequested.connect(self._state_ctx)
        sgl.addWidget(self.slist)
        sg.setLayout(sgl)
        rl.addWidget(sg)

        tg = QGroupBox("Transitions")
        tgl = QVBoxLayout()
        self.ttable = QTableWidget(0, len(self.cols))
        self.ttable.setHorizontalHeaderLabels(self.cols)
        self.ttable.horizontalHeader().setStretchLastSection(True)
        self.ttable.setMaximumHeight(145)
        self.ttable.cellChanged.connect(self._on_table_edit)
        tgl.addWidget(self.ttable)
        tbl = QHBoxLayout()
        bta = QPushButton("➕ Row")
        bta.clicked.connect(self._add_row)
        tbl.addWidget(bta)
        btr = QPushButton("➖ Row")
        btr.clicked.connect(self._del_row)
        tbl.addWidget(btr)
        btc = QPushButton("Clear")
        btc.clicked.connect(self._clear_rows)
        tbl.addWidget(btc)
        tgl.addLayout(tbl)
        tg.setLayout(tgl)
        rl.addWidget(tg)

        ig = QGroupBox("Simulation")
        igl = QVBoxLayout()
        hl2 = QHBoxLayout()
        hl2.addWidget(QLabel("Input:"))
        self.inp = QLineEdit()
        self.inp.setPlaceholderText("e.g. abba")
        self.inp.returnPressed.connect(self._run)
        hl2.addWidget(self.inp)
        igl.addLayout(hl2)
        if self.atype == "TM":
            hl2b = QHBoxLayout()
            hl2b.addWidget(QLabel("Blank:"))
            self.blank_edit = QLineEdit(BLANK)
            self.blank_edit.setMaximumWidth(50)
            hl2b.addWidget(self.blank_edit)
            igl.addLayout(hl2b)

        bl = QHBoxLayout()
        self.btn_back = QPushButton("◀")
        self.btn_back.setToolTip("Step back")
        self.btn_back.clicked.connect(self._back)
        bl.addWidget(self.btn_back)
        self.btn_step = QPushButton("▶ Step")
        self.btn_step.clicked.connect(self._step)
        bl.addWidget(self.btn_step)
        self.btn_play = QPushButton("⏵ Play")
        self.btn_play.clicked.connect(self._toggle_play)
        bl.addWidget(self.btn_play)
        self.btn_run = QPushButton("⏩ Run")
        self.btn_run.clicked.connect(self._run)
        bl.addWidget(self.btn_run)
        self.btn_reset = QPushButton("↺")
        self.btn_reset.setToolTip("Reset")
        self.btn_reset.clicked.connect(self._reset)
        bl.addWidget(self.btn_reset)
        igl.addLayout(bl)

        hl3 = QHBoxLayout()
        hl3.addWidget(QLabel("Speed:"))
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(30, 2000)
        self.speed_slider.setValue(500)
        self.speed_slider.valueChanged.connect(self._speed_changed)
        hl3.addWidget(self.speed_slider)
        self.speed_lbl = QLabel("500ms")
        hl3.addWidget(self.speed_lbl)
        igl.addLayout(hl3)

        self.sim_progress = QSlider(Qt.Horizontal)
        self.sim_progress.setRange(0, 0)
        self.sim_progress.setValue(0)
        self.sim_progress.valueChanged.connect(self._progress_changed)
        igl.addWidget(self.sim_progress)

        self.result = QLabel("")
        self.result.setAlignment(Qt.AlignCenter)
        self.result.setWordWrap(True)
        igl.addWidget(self.result)
        ig.setLayout(igl)
        rl.addWidget(ig)
        rl.addStretch()
        splitter.addWidget(rp)
        splitter.setSizes([560, 320])
        main.addWidget(splitter)

        self.tape_w = None
        self.q_w = None
        if self.atype in self.HAS_TAPE:
            self.tape_w = TapeWidget()
            main.addWidget(self.tape_w)
        if self.atype in self.HAS_Q:
            self.q_w = QuantumWidget()
            main.addWidget(self.q_w)

        self.step_lbl = QLabel("")
        self.step_lbl.setAlignment(Qt.AlignCenter)
        self.step_lbl.setStyleSheet("color:#6c7086;font-size:11px;padding:1px;")
        main.addWidget(self.step_lbl)

        desc = CAT_META[self.atype][2]
        info = QLabel(desc)
        info.setWordWrap(True)
        info.setMaximumHeight(46)
        info.setStyleSheet(
            "color:#6c7086;font-size:10px;padding:2px;"
            "background:#181825;border-radius:4px;"
        )
        main.addWidget(info)

    # ── examples ─────────────────────────────────────────────
    def _populate_examples(self):
        for e in self._examples():
            self.example_cb.addItem(e["name"])

    def _examples(self):
        E = []
        if self.atype == "DFA":
            E.append({
                "name": "Even # of a's",
                "states": {"q0": (160, 200), "q1": (370, 200)},
                "start": "q0", "accept": {"q0"},
                "trans": [["q0", "a", "q1"], ["q0", "b", "q0"],
                          ["q1", "a", "q0"], ["q1", "b", "q1"]],
                "input": "abaab",
            })
            E.append({
                "name": "Ends in 'ab'",
                "states": {"q0": (120, 200), "q1": (270, 120), "q2": (420, 200)},
                "start": "q0", "accept": {"q2"},
                "trans": [["q0", "a", "q1"], ["q0", "b", "q0"],
                          ["q1", "a", "q1"], ["q1", "b", "q2"],
                          ["q2", "a", "q1"], ["q2", "b", "q0"]],
                "input": "aab",
            })
            E.append({
                "name": "Contains '01'",
                "states": {"q0": (120, 200), "q1": (280, 200), "q2": (440, 200)},
                "start": "q0", "accept": {"q2"},
                "trans": [["q0", "0", "q1"], ["q0", "1", "q0"],
                          ["q1", "0", "q1"], ["q1", "1", "q2"],
                          ["q2", "0", "q2"], ["q2", "1", "q2"]],
                "input": "0101",
            })
        elif self.atype == "NFA":
            E.append({
                "name": "Ends in 'ab'",
                "states": {"q0": (120, 200), "q1": (280, 140), "q2": (440, 200)},
                "start": "q0", "accept": {"q2"},
                "trans": [["q0", "a", "q0"], ["q0", "a", "q1"],
                          ["q0", "b", "q0"], ["q1", "b", "q2"]],
                "input": "aab",
            })
            E.append({
                "name": "Has 'aba' (\u03b5-NFA)",
                "states": {"q0": (100, 200), "q1": (230, 200),
                           "q2": (360, 200), "q3": (490, 200)},
                "start": "q0", "accept": {"q3"},
                "trans": [["q0", "a", "q0"], ["q0", "b", "q0"],
                          ["q0", "\u03b5", "q1"], ["q1", "a", "q2"],
                          ["q2", "b", "q3"]],
                "input": "baba",
            })
        elif self.atype == "2DFA":
            E.append({
                "name": "Only a's",
                "states": {"q0": (160, 200), "q_acc": (380, 200)},
                "start": "q0", "accept": {"q_acc"},
                "trans": [["q0", "a", "q0", "R"],
                          ["q0", "\u22a2", "q0", "R"],
                          ["q0", "\u22a3", "q_acc", "L"]],
                "input": "aaa",
            })
            E.append({
                "name": "Even length",
                "states": {"q0": (160, 200), "q1": (300, 200), "q_acc": (440, 200)},
                "start": "q0", "accept": {"q_acc"},
                "trans": [["q0", "a", "q1", "R"], ["q0", "b", "q1", "R"],
                          ["q0", "\u22a3", "q_acc", "L"], ["q0", "\u22a2", "q0", "R"],
                          ["q1", "a", "q0", "R"], ["q1", "b", "q0", "R"],
                          ["q1", "\u22a2", "q1", "R"]],
                "input": "abab",
            })
        elif self.atype == "QFA":
            E.append({
                "name": "a-bias QFA",
                "states": {"q0": (160, 200), "q_acc": (370, 130), "q_rej": (370, 270)},
                "start": "q0", "accept": {"q_acc"}, "reject": {"q_rej"},
                "nonhalt": {"q0"},
                "trans": [["q0", "a", "q0", "0.7071"], ["q0", "a", "q_acc", "0.7071"],
                          ["q0", "b", "q0", "0.7071"], ["q0", "b", "q_rej", "0.7071"]],
                "input": "aab",
            })
            E.append({
                "name": "Equal superposition",
                "states": {"q0": (140, 200), "q1": (300, 130), "q_acc": (460, 200)},
                "start": "q0", "accept": {"q_acc"}, "nonhalt": {"q0", "q1"},
                "trans": [["q0", "a", "q0", "0.7071"], ["q0", "a", "q1", "0.7071"],
                          ["q0", "b", "q0", "0.7071"], ["q0", "b", "q1", "-0.7071"],
                          ["q1", "a", "q_acc", "1"], ["q1", "b", "q_acc", "1"]],
                "input": "ab",
            })
        elif self.atype == "2QFA":
            E.append({
                "name": "Simple 2QFA",
                "states": {"q0": (160, 200), "q_acc": (370, 130), "q_rej": (370, 270)},
                "start": "q0", "accept": {"q_acc"}, "reject": {"q_rej"},
                "trans": [["q0", "a", "q0", "R", "0.7071"],
                          ["q0", "a", "q_acc", "R", "0.7071"],
                          ["q0", "b", "q0", "R", "0.7071"],
                          ["q0", "b", "q_rej", "R", "0.7071"],
                          ["q0", "\u22a2", "q0", "R", "1"],
                          ["q0", "\u22a3", "q0", "L", "1"]],
                "input": "ab",
            })
        elif self.atype == "TM":
            E.append({
                "name": "a^n b^n checker",
                "states": {"q0": (100, 200), "q1": (230, 120), "q2": (230, 280),
                           "q3": (370, 200), "q_acc": (500, 200)},
                "start": "q0", "accept": {"q_acc"},
                "trans": [["q0", "a", "q1", "X", "R"],
                          ["q0", "Y", "q3", "Y", "R"],
                          ["q1", "a", "q1", "a", "R"],
                          ["q1", "Y", "q1", "Y", "R"],
                          ["q1", "b", "q2", "Y", "L"],
                          ["q2", "a", "q2", "a", "L"],
                          ["q2", "Y", "q2", "Y", "L"],
                          ["q2", "X", "q0", "X", "R"],
                          ["q3", "Y", "q3", "Y", "R"],
                          ["q3", BLANK, "q_acc", BLANK, "R"]],
                "input": "aabb",
            })
            E.append({
                "name": "Binary increment",
                "states": {"q0": (160, 200), "q1": (320, 200), "q_acc": (460, 200)},
                "start": "q0", "accept": {"q_acc"},
                "trans": [["q0", "0", "q0", "0", "R"],
                          ["q0", "1", "q0", "1", "R"],
                          ["q0", BLANK, "q1", BLANK, "L"],
                          ["q1", "0", "q_acc", "1", "R"],
                          ["q1", "1", "q1", "0", "L"],
                          ["q1", BLANK, "q_acc", "1", "R"]],
                "input": "1011",
            })
            E.append({
                "name": "Palindrome (0/1)",
                "states": {"q0": (100, 200), "q1": (220, 100), "q2": (220, 300),
                           "q3": (350, 100), "q4": (350, 300), "q5": (460, 200),
                           "q_acc": (560, 200)},
                "start": "q0", "accept": {"q_acc"},
                "trans": [["q0", "0", "q1", BLANK, "R"],
                          ["q0", "1", "q2", BLANK, "R"],
                          ["q0", BLANK, "q_acc", BLANK, "R"],
                          ["q1", "0", "q1", "0", "R"],
                          ["q1", "1", "q1", "1", "R"],
                          ["q1", BLANK, "q3", BLANK, "L"],
                          ["q2", "0", "q2", "0", "R"],
                          ["q2", "1", "q2", "1", "R"],
                          ["q2", BLANK, "q4", BLANK, "L"],
                          ["q3", "0", "q5", BLANK, "L"],
                          ["q3", BLANK, "q_acc", BLANK, "L"],
                          ["q4", "1", "q5", BLANK, "L"],
                          ["q4", BLANK, "q_acc", BLANK, "L"],
                          ["q5", "0", "q5", "0", "L"],
                          ["q5", "1", "q5", "1", "L"],
                          ["q5", BLANK, "q0", BLANK, "R"]],
                "input": "101",
            })
        return E

    def _load_example(self, idx):
        if idx < 0:
            return
        exs = self._examples()
        if idx >= len(exs):
            return
        ex = exs[idx]
        self._reset()
        self.states.clear()
        self.accept_states.clear()
        self.reject_states.clear()
        self.nonhalting_states.clear()
        self.start_state = None
        for name, (x, y) in ex.get("states", {}).items():
            self.states[name] = AState(name, x, y)
        self.start_state = ex.get("start")
        self.accept_states = set(ex.get("accept", []))
        self.reject_states = set(ex.get("reject", []))
        self.nonhalting_states = set(ex.get("nonhalt", []))
        self.ttable.setRowCount(0)
        self.ttable.blockSignals(True)
        for row in ex.get("trans", []):
            r = self.ttable.rowCount()
            self.ttable.insertRow(r)
            for c, v in enumerate(row):
                self.ttable.setItem(r, c, QTableWidgetItem(str(v)))
        self.ttable.blockSignals(False)
        self.inp.setText(ex.get("input", ""))
        self._sync_canvas()
        self._refresh_list()

    # ── state management ─────────────────────────────────────
    def _add_state(self):
        name = self.sn_edit.text().strip()
        if not name or name in self.states:
            return
        n = len(self.states)
        cx, cy = 260, 200
        angle = 2 * math.pi * n / max(n + 1, 3) - math.pi / 2
        x = cx + 130 * math.cos(angle)
        y = cy + 130 * math.sin(angle)
        self.states[name] = AState(name, x, y)
        self.sn_edit.clear()
        self._sync_canvas()
        self._refresh_list()

    def _canvas_add_state(self, wx, wy):
        name, ok = QInputDialog.getText(self, "Add State", "State name:")
        if ok and name and name not in self.states:
            self.states[name] = AState(name, wx, wy)
            self._sync_canvas()
            self._refresh_list()

    def _del_state(self):
        item = self.slist.currentItem()
        if not item:
            return
        name = item.data(Qt.UserRole)
        if name is None:
            return
        self.states.pop(name, None)
        self.accept_states.discard(name)
        self.reject_states.discard(name)
        self.nonhalting_states.discard(name)
        if self.start_state == name:
            self.start_state = None
        self._sync_canvas()
        self._refresh_list()

    def _refresh_list(self):
        if not self._ui_ready:
            return
        self.slist.clear()
        for n in self.states:
            tags = []
            if n == self.start_state:
                tags.append("\u25b6Start")
            if n in self.accept_states:
                tags.append("\u2713Acc")
            if n in self.reject_states:
                tags.append("\u2717Rej")
            if n in self.nonhalting_states:
                tags.append("\u27f3NH")
            txt = f"{n}  {' '.join(tags)}" if tags else n
            it = QListWidgetItem(txt)
            it.setData(Qt.UserRole, n)
            self.slist.addItem(it)

    def _state_ctx(self, pos):
        item = self.slist.currentItem()
        if not item:
            return
        name = item.data(Qt.UserRole)
        if name is None:
            return
        menu = QMenu(self)
        a1 = menu.addAction("\u25b6 Set as Start")
        a2 = menu.addAction("\u2713 Toggle Accept")
        a3 = menu.addAction("\u2717 Toggle Reject")
        a4 = None
        if self.atype in ("QFA", "2QFA"):
            a4 = menu.addAction("\u27f3 Toggle Non-Halting")
        act = menu.exec(self.slist.mapToGlobal(pos))
        if act == a1:
            self.start_state = name
        elif act == a2:
            self.accept_states ^= {name}
        elif act == a3:
            self.reject_states ^= {name}
        elif a4 and act == a4:
            self.nonhalting_states ^= {name}
        self._sync_canvas()
        self._refresh_list()

    def _sync_canvas(self):
        self.canvas.states = self.states
        self.canvas.start_state = self.start_state
        self.canvas.accept_states = self.accept_states
        self._rebuild_transitions()
        self.canvas.update()

    # ── transition management ────────────────────────────────
    def _add_row(self):
        r = self.ttable.rowCount()
        self.ttable.insertRow(r)
        defs = {"From": "q0", "Symbol": "a", "To": "q1", "Dir": "R",
                "Amplitude": "1", "Ampl": "1", "Read": "a", "Write": "b"}
        for c, col in enumerate(self.cols):
            self.ttable.setItem(r, c, QTableWidgetItem(defs.get(col, "")))

    def _del_row(self):
        r = self.ttable.currentRow()
        if r >= 0:
            self.ttable.removeRow(r)
        self._rebuild_transitions()

    def _clear_rows(self):
        self.ttable.setRowCount(0)
        self._rebuild_transitions()

    def _on_table_edit(self, row, col):
        self._rebuild_transitions()

    def _read_trans(self):
        result = []
        for r in range(self.ttable.rowCount()):
            row = {}
            for c, col in enumerate(self.cols):
                it = self.ttable.item(r, c)
                row[col] = it.text().strip() if it else ""
            result.append(row)
        return result

    def _rebuild_transitions(self):
        trans = self._read_trans()
        td = []
        for t in trans:
            fr = t.get(self.cols[0], "")
            to = t.get(self.cols[2], "")
            sym = t.get(self.cols[1], "")
            extras = []
            if "Dir" in t and t["Dir"]:
                extras.append(t["Dir"])
            if "Write" in t and t["Write"]:
                extras.append(f"\u2192{t['Write']}")
            if "Amplitude" in t and t["Amplitude"]:
                extras.append(f"\u03b1={t['Amplitude']}")
            if "Ampl" in t and t["Ampl"]:
                extras.append(f"\u03b1={t['Ampl']}")
            lbl = sym
            if extras:
                lbl += " " + " ".join(extras)
            if fr and to and fr in self.states and to in self.states:
                td.append((fr, to, lbl))
        self.canvas.transition_data = td
        self.canvas.update()

    def _canvas_connect(self, fr, to):
        r = self.ttable.rowCount()
        self.ttable.insertRow(r)
        self.ttable.setItem(r, 0, QTableWidgetItem(fr))
        self.ttable.setItem(r, 1, QTableWidgetItem("a"))
        self.ttable.setItem(r, 2, QTableWidgetItem(to))
        for c in range(3, len(self.cols)):
            defval = "R" if self.cols[c] == "Dir" else "1"
            self.ttable.setItem(r, c, QTableWidgetItem(defval))
        self._rebuild_transitions()

    # ── simulation controls ──────────────────────────────────
    def _step(self):
        if not self.sim_path:
            self._start_sim()
        if self.sim_path and self.sim_step < len(self.sim_path) - 1:
            self.sim_step += 1
            self._show_step()
        elif self.sim_path:
            self._show_result()
            self._stop_play()

    def _back(self):
        if self.sim_path and self.sim_step > 0:
            self.sim_step -= 1
            self._show_step()

    def _run(self):
        if not self.sim_path:
            self._start_sim()
        if self.sim_path:
            self.sim_step = len(self.sim_path) - 1
            self._show_step()
            self._show_result()
            self._stop_play()

    def _reset(self):
        self._stop_play()
        self.sim_path = []
        self.sim_step = 0
        self.canvas.highlighted = set()
        self.canvas.update()
        if not self._ui_ready:
            return
        self.result.setText("")
        self.step_lbl.setText("")
        self.sim_progress.setRange(0, 0)
        self.sim_progress.setValue(0)
        if self.tape_w:
            self.tape_w.set_tape([], -1)
        if self.q_w:
            self.q_w.set_amplitudes({})

    def _toggle_play(self):
        if self._anim_timer.isActive():
            self._stop_play()
        else:
            if not self.sim_path:
                self._start_sim()
            self._anim_timer.start(self._anim_speed)
            self.btn_play.setText("\u23f8 Pause")

    def _stop_play(self):
        self._anim_timer.stop()
        if self._ui_ready and hasattr(self, "btn_play"):
            self.btn_play.setText("\u23f5 Play")

    def _speed_changed(self, val):
        self._anim_speed = val
        if self._ui_ready and hasattr(self, "speed_lbl"):
            self.speed_lbl.setText(f"{val}ms")
        if self._anim_timer.isActive():
            self._anim_timer.setInterval(val)

    def _progress_changed(self, val):
        if self.sim_path and 0 <= val < len(self.sim_path):
            self.sim_step = val
            self._show_step()

    def _start_sim(self):
        inp = self.inp.text()
        self.sim_step = 0
        self._rebuild_transitions()
        try:
            if self.atype == "DFA":
                ok, path, msg = self._sim_dfa(inp)
            elif self.atype == "NFA":
                ok, path, msg = self._sim_nfa(inp)
            elif self.atype == "2DFA":
                ok, path, msg = self._sim_2dfa(inp)
            elif self.atype == "QFA":
                ok, path, msg = self._sim_qfa(inp)
            elif self.atype == "2QFA":
                ok, path, msg = self._sim_2qfa(inp)
            elif self.atype == "TM":
                ok, path, msg = self._sim_tm(inp)
            else:
                return
            self.sim_path = path
            self._sim_ok = ok
            self._sim_msg = msg
            if self.sim_path:
                self.sim_progress.setRange(0, len(self.sim_path) - 1)
                self.sim_progress.setValue(0)
                self._show_step()
        except Exception as ex:
            self.result.setText(f"\u26a0 Error: {ex}")
            self.result.setStyleSheet("color:#f38ba8;font-weight:bold;")

    def _show_step(self):
        if not self.sim_path or self.sim_step >= len(self.sim_path):
            return
        entry = self.sim_path[self.sim_step]
        self.step_lbl.setText(f"Step {self.sim_step} / {len(self.sim_path) - 1}")
        self.sim_progress.blockSignals(True)
        self.sim_progress.setValue(self.sim_step)
        self.sim_progress.blockSignals(False)

        if self.atype == "DFA":
            self.canvas.highlighted = {entry} if entry else set()
            self.canvas.update()
        elif self.atype == "NFA":
            self.canvas.highlighted = set(entry) if entry else set()
            self.canvas.update()
        elif self.atype == "2DFA":
            st, hd, tape = entry
            self.canvas.highlighted = {st} if st else set()
            self.canvas.update()
            if self.tape_w:
                self.tape_w.set_tape(tape, hd)
        elif self.atype == "TM":
            st, hd, td = entry
            self.canvas.highlighted = {st} if st else set()
            self.canvas.update()
            if self.tape_w:
                keys = sorted(td.keys())
                if keys:
                    lo, hi = keys[0], keys[-1]
                    cells = [td.get(i, BLANK) for i in range(lo, hi + 1)]
                    self.tape_w.set_tape(cells, hd - lo)
        elif self.atype == "QFA":
            amps, pa = entry
            hl = {n for n, a in zip(self.states, amps) if abs(a) > 0.01}
            self.canvas.highlighted = hl
            self.canvas.update()
            if self.q_w:
                self.q_w.set_amplitudes(
                    {n: a for n, a in zip(self.states, amps) if abs(a) > 0.001}
                )
        elif self.atype == "2QFA":
            configs, pa = entry
            hl = {st for st, hd in configs}
            self.canvas.highlighted = hl
            self.canvas.update()
            if self.q_w:
                sa = defaultdict(complex)
                for (st, hd), amp in configs.items():
                    sa[st] += amp
                self.q_w.set_amplitudes(
                    {n: a for n, a in sa.items() if abs(a) > 0.001}
                )

    def _show_result(self):
        ok, msg = self._sim_ok, self._sim_msg
        if ok:
            self.result.setText(f"\u2713 ACCEPTED \u2014 {msg}")
            self.result.setStyleSheet("color:#a6e3a1;font-weight:bold;font-size:13px;")
        else:
            self.result.setText(f"\u2717 REJECTED \u2014 {msg}")
            self.result.setStyleSheet("color:#f38ba8;font-weight:bold;font-size:13px;")

    # ── simulation engines ───────────────────────────────────
    def _sim_dfa(self, inp):
        if not self.start_state:
            return False, [], "No start state"
        trans = self._read_trans()
        cur = self.start_state
        path = [cur]
        for sym in inp:
            found = False
            for t in trans:
                if t[self.cols[0]] == cur and t[self.cols[1]] == sym:
                    cur = t[self.cols[2]]
                    found = True
                    break
            if not found:
                return False, path, f"Stuck at {cur} on '{sym}'"
            path.append(cur)
        ok = cur in self.accept_states
        return ok, path, "Accepted" if ok else f"Rejected (ended at {cur})"

    def _sim_nfa(self, inp):
        if not self.start_state:
            return False, [], "No start state"
        trans = self._read_trans()

        def eps_closure(ss):
            cl = set(ss)
            stk = list(ss)
            while stk:
                s = stk.pop()
                for t in trans:
                    if t[self.cols[0]] == s and t[self.cols[1]] in ("\u03b5", ""):
                        ns = t[self.cols[2]]
                        if ns not in cl:
                            cl.add(ns)
                            stk.append(ns)
            return frozenset(cl)

        cur = eps_closure({self.start_state})
        path = [cur]
        for sym in inp:
            nxt = set()
            for s in cur:
                for t in trans:
                    if t[self.cols[0]] == s and t[self.cols[1]] == sym:
                        nxt.add(t[self.cols[2]])
            cur = eps_closure(nxt)
            if not cur:
                return False, path, f"No transition on '{sym}'"
            path.append(cur)
        ok = bool(cur & self.accept_states)
        return ok, path, "Accepted" if ok else "Rejected"

    def _sim_2dfa(self, inp, max_steps=500):
        if not self.start_state:
            return False, [], "No start state"
        trans = self._read_trans()
        tape = ["\u22a2"] + list(inp) + ["\u22a3"]
        head = 1
        cur = self.start_state
        path = [(cur, head, tape[:])]
        for _ in range(max_steps):
            sym = tape[head] if 0 <= head < len(tape) else "\u22a3"
            found = False
            for t in trans:
                if t[self.cols[0]] == cur and t[self.cols[1]] == sym:
                    cur = t[self.cols[2]]
                    d = t.get("Dir", "R")
                    if d == "R":
                        head += 1
                    elif d == "L":
                        head -= 1
                    found = True
                    break
            if not found:
                return False, path, f"Stuck at {cur} on '{sym}'"
            path.append((cur, head, tape[:]))
            if cur in self.accept_states:
                return True, path, "Accepted"
            if head < 0 or head >= len(tape):
                return False, path, "Head out of bounds"
        return False, path, "Max steps exceeded"

    def _sim_qfa(self, inp, max_steps=500):
        if not self.start_state:
            return False, [], "No start state"
        trans = self._read_trans()
        sl = list(self.states.keys())
        n = len(sl)
        idx = {s: i for i, s in enumerate(sl)}
        psi = [0j] * n
        if self.start_state in idx:
            psi[idx[self.start_state]] = 1.0 + 0j
        pa = 0.0
        path = [(psi[:], pa)]
        for sym in inp:
            U = [[0j] * n for _ in range(n)]
            has_t = False
            for t in trans:
                if t[self.cols[1]] == sym:
                    fr, to = t[self.cols[0]], t[self.cols[2]]
                    amp = parse_amp(t.get("Amplitude", "1"))
                    if fr in idx and to in idx:
                        U[idx[to]][idx[fr]] += amp
                        has_t = True
            if not has_t:
                for i in range(n):
                    U[i][i] = 1.0 + 0j
            new_psi = [0j] * n
            for i in range(n):
                for j in range(n):
                    new_psi[i] += U[i][j] * psi[j]
            psi = new_psi
            acc_p = sum(abs(psi[idx[s]]) ** 2 for s in self.accept_states if s in idx)
            rej_p = sum(abs(psi[idx[s]]) ** 2 for s in self.reject_states if s in idx)
            nh_p = sum(abs(psi[idx[s]]) ** 2 for s in self.nonhalting_states if s in idx)
            tot = acc_p + rej_p + nh_p
            if tot > 1e-10:
                pa += acc_p * (1 - pa)
                if nh_p > 1e-10:
                    for s in sl:
                        if s in self.nonhalting_states and s in idx:
                            psi[idx[s]] /= math.sqrt(nh_p / tot)
                        elif s in idx:
                            psi[idx[s]] = 0j
            path.append((psi[:], pa))
        fa = sum(abs(psi[idx[s]]) ** 2 for s in self.accept_states if s in idx)
        total = pa + fa * (1 - pa)
        ok = total > 0.5
        return ok, path, f"P(accept)={total:.4f}"

    def _sim_2qfa(self, inp, max_steps=200):
        if not self.start_state:
            return False, [], "No start state"
        trans = self._read_trans()
        tape = ["\u22a2"] + list(inp) + ["\u22a3"]
        tl = len(tape)
        configs = {(self.start_state, 1): 1.0 + 0j}
        pa = 0.0
        path = [(dict(configs), pa)]
        for _ in range(max_steps):
            nc = defaultdict(complex)
            for (st, hd), amp in configs.items():
                if abs(amp) < 1e-12 or hd < 0 or hd >= tl:
                    continue
                sym = tape[hd]
                found = False
                for t in trans:
                    if t[self.cols[0]] == st and t[self.cols[1]] == sym:
                        ns = t[self.cols[2]]
                        d = t.get("Dir", "R")
                        a = parse_amp(t.get("Ampl", "1"))
                        nh = hd
                        if d == "R":
                            nh += 1
                        elif d == "L":
                            nh -= 1
                        na = a * amp
                        if ns in self.accept_states:
                            pa += abs(na) ** 2
                        elif ns in self.reject_states:
                            pass
                        else:
                            nc[(ns, nh)] += na
                        found = True
                if not found:
                    nc[(st, hd)] += amp
            configs = {k: v for k, v in nc.items() if abs(v) > 1e-12}
            path.append((dict(configs), pa))
            if not configs:
                break
        ok = pa > 0.5
        return ok, path, f"P(accept)={pa:.4f}"

    def _sim_tm(self, inp, max_steps=1000):
        if not self.start_state:
            return False, [], "No start state"
        trans = self._read_trans()
        blank = self.blank_edit.text() if hasattr(self, "blank_edit") else BLANK
        tape = defaultdict(lambda: blank)
        for i, c in enumerate(inp):
            tape[i] = c
        head = 0
        cur = self.start_state
        path = [(cur, head, dict(tape))]
        for _ in range(max_steps):
            if cur in self.accept_states:
                return True, path, "Accepted"
            if cur in self.reject_states:
                return False, path, "Rejected"
            sym = tape[head]
            found = False
            for t in trans:
                if t[self.cols[0]] == cur and t[self.cols[1]] == sym:
                    cur = t[self.cols[2]]
                    tape[head] = t["Write"]
                    d = t["Dir"]
                    if d == "R":
                        head += 1
                    elif d == "L":
                        head -= 1
                    found = True
                    break
            if not found:
                return False, path, f"Stuck at {cur} on '{sym}'"
            path.append((cur, head, dict(tape)))
        return False, path, "Max steps exceeded"

    # ── save / load ──────────────────────────────────────────
    def save_data(self):
        trans = self._read_trans()
        states = {}
        for n, s in self.states.items():
            states[n] = {
                "x": s.x, "y": s.y,
                "is_start": n == self.start_state,
                "is_accept": n in self.accept_states,
                "is_reject": n in self.reject_states,
                "is_nonhalt": n in self.nonhalting_states,
            }
        return {
            "type": self.atype,
            "states": states,
            "transitions": trans,
            "input": self.inp.text(),
        }

    def load_data(self, data):
        self._reset()
        self.states.clear()
        self.accept_states.clear()
        self.reject_states.clear()
        self.nonhalting_states.clear()
        self.start_state = None
        for n, sd in data.get("states", {}).items():
            self.states[n] = AState(n, sd.get("x", 200), sd.get("y", 200))
            if sd.get("is_start"):
                self.start_state = n
            if sd.get("is_accept"):
                self.accept_states.add(n)
            if sd.get("is_reject"):
                self.reject_states.add(n)
            if sd.get("is_nonhalt"):
                self.nonhalting_states.add(n)
        self.ttable.setRowCount(0)
        self.ttable.blockSignals(True)
        for t in data.get("transitions", []):
            r = self.ttable.rowCount()
            self.ttable.insertRow(r)
            for c, col in enumerate(self.cols):
                self.ttable.setItem(r, c, QTableWidgetItem(str(t.get(col, ""))))
        self.ttable.blockSignals(False)
        self.inp.setText(data.get("input", ""))
        self._sync_canvas()
        self._refresh_list()


# ═══════════════════════════════════════════════════════════════
#  MainWindow
# ═══════════════════════════════════════════════════════════════
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Automata Theory Visualizer")
        self.resize(1200, 800)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.setCentralWidget(self.tabs)
        types = ["DFA", "NFA", "2DFA", "QFA", "2QFA", "TM"]
        for t in types:
            tab = AutomatonTab(t)
            _, icon, _ = CAT_META[t]
            self.tabs.addTab(tab, f"  {icon} {t}  ")
        self._build_menu()
        self._build_toolbar()
        self.statusBar().showMessage(
            "Double-click canvas \u2192 add state  \u2022  Drag states to move  \u2022  "
            "Middle-drag to pan  \u2022  Scroll to zoom  \u2022  "
            "Right-click state list \u2192 Start/Accept/Reject  \u2022  "
            "Right-drag between states \u2192 add transition"
        )
        self.statusBar().setStyleSheet("color:#6c7086;font-size:11px;")
        QShortcut(QKeySequence(Qt.Key_Space), self, self._cur_step)
        QShortcut(QKeySequence("Ctrl+R"), self, self._cur_reset)
        QShortcut(QKeySequence("Ctrl+Return"), self, self._cur_run)
        QShortcut(QKeySequence("Ctrl+Left"), self, self._cur_back)

    def _cur_tab(self):
        return self.tabs.currentWidget()

    def _cur_step(self):
        self._cur_tab()._step()

    def _cur_reset(self):
        self._cur_tab()._reset()

    def _cur_run(self):
        self._cur_tab()._run()

    def _cur_back(self):
        self._cur_tab()._back()

    def _build_menu(self):
        mb = self.menuBar()
        fm = mb.addMenu("&File")
        fm.addAction("New", self._new_automaton, QKeySequence("Ctrl+N"))
        fm.addAction("Open...", self._open_file, QKeySequence("Ctrl+O"))
        fm.addAction("Save...", self._save_file, QKeySequence("Ctrl+S"))
        fm.addSeparator()
        fm.addAction("Export PNG...", self._export_png, QKeySequence("Ctrl+E"))
        fm.addSeparator()
        fm.addAction("Quit", self.close, QKeySequence("Ctrl+Q"))
        hm = mb.addMenu("&Help")
        hm.addAction("About", self._about)
        hm.addAction("Shortcuts", self._shortcuts)

    def _build_toolbar(self):
        tb = self.addToolBar("Main")
        tb.setMovable(False)
        tb.addAction("\U0001f4c1 New", self._new_automaton)
        tb.addAction("\U0001f4c2 Open", self._open_file)
        tb.addAction("\U0001f4be Save", self._save_file)
        tb.addAction("\U0001f5bc Export", self._export_png)
        tb.addSeparator()
        tb.addAction("\u25c0 Back", self._cur_back)
        tb.addAction("\u25b6 Step", self._cur_step)
        tb.addAction("\u23f5 Play", self._toggle_play)
        tb.addAction("\u23e9 Run", self._cur_run)
        tb.addAction("\u21ba Reset", self._cur_reset)

    def _toggle_play(self):
        self._cur_tab()._toggle_play()

    def _new_automaton(self):
        tab = self._cur_tab()
        tab._reset()
        tab.states.clear()
        tab.accept_states.clear()
        tab.reject_states.clear()
        tab.nonhalting_states.clear()
        tab.start_state = None
        tab.ttable.setRowCount(0)
        tab._sync_canvas()
        tab._refresh_list()
        tab.inp.clear()

    def _open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open Automaton", "", "JSON (*.json)")
        if path:
            try:
                with open(path) as f:
                    data = json.load(f)
                tab = self._cur_tab()
                tab.load_data(data)
                self.statusBar().showMessage(f"Loaded: {path}")
            except Exception as ex:
                QMessageBox.warning(self, "Error", f"Failed to load: {ex}")

    def _save_file(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Automaton", "", "JSON (*.json)")
        if path:
            try:
                data = self._cur_tab().save_data()
                with open(path, "w") as f:
                    json.dump(data, f, indent=2)
                self.statusBar().showMessage(f"Saved: {path}")
            except Exception as ex:
                QMessageBox.warning(self, "Error", f"Failed to save: {ex}")

    def _export_png(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export PNG", "", "PNG (*.png)")
        if path:
            try:
                pixmap = self._cur_tab().canvas.grab()
                pixmap.save(path, "PNG")
                self.statusBar().showMessage(f"Exported: {path}")
            except Exception as ex:
                QMessageBox.warning(self, "Error", f"Failed to export: {ex}")

    def _about(self):
        QMessageBox.about(
            self, "About",
            "<h2>Automata Theory Visualizer</h2>"
            "<p>Interactive visualizer for DFA, NFA, 2DFA, QFA, 2QFA, and "
            "Turing Machines.</p>"
            "<p>Built with PySide6 (Qt for Python).</p>"
            "<p>Features: interactive state diagrams, step-by-step simulation, "
            "animation with play/pause, forward/backward stepping, speed control, "
            "quantum amplitude display, tape visualization, save/load JSON, "
            "PNG export, zoom/pan canvas, right-drag transitions.</p>",
        )

    def _shortcuts(self):
        QMessageBox.information(
            self, "Keyboard Shortcuts",
            "<b>Space</b> \u2014 Step forward<br>"
            "<b>Ctrl+R</b> \u2014 Reset simulation<br>"
            "<b>Ctrl+Enter</b> \u2014 Run all steps<br>"
            "<b>Ctrl+Left</b> \u2014 Step backward<br>"
            "<b>Ctrl+N</b> \u2014 New automaton<br>"
            "<b>Ctrl+O</b> \u2014 Open file<br>"
            "<b>Ctrl+S</b> \u2014 Save file<br>"
            "<b>Ctrl+E</b> \u2014 Export PNG<br>"
            "<b>Middle-drag</b> \u2014 Pan canvas<br>"
            "<b>Scroll</b> \u2014 Zoom canvas<br>"
            "<b>Double-click canvas</b> \u2014 Add state<br>"
            "<b>Right-drag state\u2192state</b> \u2014 Add transition",
        )


# ═══════════════════════════════════════════════════════════════
#  Dark Theme Stylesheet
# ═══════════════════════════════════════════════════════════════
DARK_STYLE = """
QMainWindow, QWidget {
    background: #1e1e2e; color: #cdd6f4;
    font-family: 'Segoe UI', 'Helvetica Neue', sans-serif; font-size: 12px;
}
QTabWidget::pane { border: 1px solid #313244; background: #1e1e2e; }
QTabBar::tab {
    background: #313244; color: #bac2de; padding: 8px 16px; margin-right: 2px;
    border-top-left-radius: 6px; border-top-right-radius: 6px; font-size: 12px;
}
QTabBar::tab:selected { background: #45475a; color: #f9e2af; font-weight: bold; }
QTabBar::tab:hover { background: #585b70; }
QGroupBox {
    border: 1px solid #45475a; border-radius: 6px; margin-top: 10px;
    padding-top: 16px; font-weight: bold; color: #89b4fa; font-size: 11px;
}
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 6px; }
QPushButton {
    background: #45475a; color: #cdd6f4; border: 1px solid #585b70;
    padding: 5px 10px; border-radius: 4px; font-size: 11px;
}
QPushButton:hover { background: #585b70; color: #f9e2af; }
QPushButton:pressed { background: #6c7086; }
QLineEdit {
    background: #313244; color: #cdd6f4; border: 1px solid #45475a;
    padding: 4px 8px; border-radius: 4px; font-size: 12px;
}
QLineEdit:focus { border-color: #89b4fa; }
QListWidget {
    background: #313244; color: #cdd6f4; border: 1px solid #45475a;
    border-radius: 4px; font-size: 11px;
}
QListWidget::item:selected { background: #45475a; color: #f9e2af; }
QComboBox {
    background: #313244; color: #cdd6f4; border: 1px solid #45475a;
    padding: 4px 8px; border-radius: 4px;
}
QComboBox::drop-down { border: none; }
QComboBox QAbstractItemView {
    background: #313244; color: #cdd6f4; selection-background-color: #45475a;
}
QTableWidget {
    background: #313244; color: #cdd6f4; border: 1px solid #45475a;
    gridline-color: #45475a; font-size: 11px;
}
QTableWidget::item { padding: 1px; }
QTableWidget::item:selected { background: #45475a; color: #f9e2af; }
QHeaderView::section {
    background: #45475a; color: #89b4fa; padding: 3px;
    border: 1px solid #313244; font-size: 10px; font-weight: bold;
}
QSlider::groove:horizontal { background: #313244; height: 6px; border-radius: 3px; }
QSlider::handle:horizontal {
    background: #89b4fa; width: 14px; margin: -4px 0; border-radius: 7px;
}
QSlider::sub-page:horizontal { background: #45475a; border-radius: 3px; }
QScrollBar:vertical { background: #1e1e2e; width: 10px; }
QScrollBar::handle:vertical { background: #585b70; border-radius: 4px; min-height: 20px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: #1e1e2e; height: 10px; }
QScrollBar::handle:horizontal { background: #585b70; border-radius: 4px; min-width: 20px; }
QSplitter::handle { background: #313244; width: 3px; }
QToolBar {
    background: #181825; border-bottom: 1px solid #313244;
    spacing: 4px; padding: 2px;
}
QToolBar QToolButton {
    background: #313244; color: #cdd6f4; border: 1px solid #45475a;
    padding: 4px 8px; border-radius: 3px; font-size: 11px;
}
QToolBar QToolButton:hover { background: #45475a; color: #f9e2af; }
QMenuBar { background: #181825; color: #cdd6f4; border-bottom: 1px solid #313244; }
QMenuBar::item:selected { background: #45475a; }
QMenu { background: #313244; color: #cdd6f4; border: 1px solid #45475a; }
QMenu::item:selected { background: #45475a; color: #f9e2af; }
QStatusBar { background: #181825; color: #6c7086; }
QLabel { color: #cdd6f4; }
QMessageBox { background: #1e1e2e; }
"""


# ═══════════════════════════════════════════════════════════════
#  Entry Point
# ═══════════════════════════════════════════════════════════════
def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLE)
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#1e1e2e"))
    pal.setColor(QPalette.WindowText, QColor("#cdd6f4"))
    pal.setColor(QPalette.Base, QColor("#313244"))
    pal.setColor(QPalette.AlternateBase, QColor("#45475a"))
    pal.setColor(QPalette.Text, QColor("#cdd6f4"))
    pal.setColor(QPalette.Button, QColor("#45475a"))
    pal.setColor(QPalette.ButtonText, QColor("#cdd6f4"))
    pal.setColor(QPalette.Highlight, QColor("#89b4fa"))
    pal.setColor(QPalette.HighlightedText, QColor("#1e1e2e"))
    pal.setColor(QPalette.ToolTipBase, QColor("#313244"))
    pal.setColor(QPalette.ToolTipText, QColor("#cdd6f4"))
    app.setPalette(pal)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()