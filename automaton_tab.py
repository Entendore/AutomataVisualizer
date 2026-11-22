"""
Single tab widget that hosts the canvas, controls, and wiring
for one automaton type (DFA / NFA / 2DFA / QFA / 2QFA / TM).
"""

import math
from collections import defaultdict

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QGroupBox, QLabel,
    QPushButton, QLineEdit, QTableWidget, QTableWidgetItem, QListWidget,
    QListWidgetItem, QComboBox, QSlider, QMenu, QInputDialog,
)
from PySide6.QtCore import Qt, QTimer

from constants import AState, BLANK, CAT_META, AUTOMATON_COLS, HAS_TAPE, HAS_QUANTUM
from state_canvas import StateCanvas
from tape_widget import TapeWidget
from quantum_widget import QuantumWidget
from examples import get_examples
from sim_classical import sim_dfa, sim_nfa, sim_2dfa, sim_tm
from sim_quantum import sim_qfa, sim_2qfa


class AutomatonTab(QWidget):
    def __init__(self, atype, parent=None):
        super().__init__(parent)
        self.atype = atype
        self.cols = AUTOMATON_COLS[atype]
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
        self._ui_ready = False
        self._build_ui()
        self._ui_ready = True
        self._load_example(0)

    # ═══════════════════════════════════════════════════════════
    #  UI construction
    # ═══════════════════════════════════════════════════════════
    def _build_ui(self):
        main = QVBoxLayout(self)
        main.setSpacing(4)
        splitter = QSplitter(Qt.Horizontal)

        # ── canvas ────────────────────────────────────────────
        self.canvas = StateCanvas()
        self.canvas.state_moved.connect(self._rebuild_transitions)
        self.canvas.request_add_state.connect(self._canvas_add_state)
        self.canvas.request_connect.connect(self._canvas_connect)
        splitter.addWidget(self.canvas)

        # ── right panel ───────────────────────────────────────
        rp = QWidget()
        rl = QVBoxLayout(rp)
        rl.setSpacing(4)
        rl.setContentsMargins(4, 4, 4, 4)

        # example selector
        hl0 = QHBoxLayout()
        hl0.addWidget(QLabel("Example:"))
        self.example_cb = QComboBox()
        self.example_cb.blockSignals(True)
        for e in get_examples(self.atype):
            self.example_cb.addItem(e["name"])
        self.example_cb.blockSignals(False)
        self.example_cb.currentIndexChanged.connect(self._load_example)
        hl0.addWidget(self.example_cb)
        rl.addLayout(hl0)

        # states group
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

        # transitions group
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

        # simulation group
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

        # bottom widgets
        self.tape_w = None
        self.q_w = None
        if self.atype in HAS_TAPE:
            self.tape_w = TapeWidget()
            main.addWidget(self.tape_w)
        if self.atype in HAS_QUANTUM:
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

    # ═══════════════════════════════════════════════════════════
    #  Examples
    # ═══════════════════════════════════════════════════════════
    def _load_example(self, idx):
        if idx < 0:
            return
        exs = get_examples(self.atype)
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

    # ═══════════════════════════════════════════════════════════
    #  State management
    # ═══════════════════════════════════════════════════════════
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

    # ═══════════════════════════════════════════════════════════
    #  Transition management
    # ═══════════════════════════════════════════════════════════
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

    # ═══════════════════════════════════════════════════════════
    #  Simulation controls
    # ═══════════════════════════════════════════════════════════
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

    # ── launch simulation ────────────────────────────────────
    def _start_sim(self):
        inp = self.inp.text()
        self.sim_step = 0
        self._rebuild_transitions()
        trans = self._read_trans()
        try:
            if self.atype == "DFA":
                ok, path, msg = sim_dfa(
                    self.start_state, self.accept_states, trans, self.cols, inp)
            elif self.atype == "NFA":
                ok, path, msg = sim_nfa(
                    self.start_state, self.accept_states, trans, self.cols, inp)
            elif self.atype == "2DFA":
                ok, path, msg = sim_2dfa(
                    self.start_state, self.accept_states, trans, self.cols, inp)
            elif self.atype == "QFA":
                ok, path, msg = sim_qfa(
                    self.start_state, self.accept_states, self.reject_states,
                    self.nonhalting_states, self.states.keys(), trans,
                    self.cols, inp)
            elif self.atype == "2QFA":
                ok, path, msg = sim_2qfa(
                    self.start_state, self.accept_states, self.reject_states,
                    self.nonhalting_states, self.states.keys(), trans,
                    self.cols, inp)
            elif self.atype == "TM":
                blank = self.blank_edit.text() if hasattr(self, "blank_edit") else BLANK
                ok, path, msg = sim_tm(
                    self.start_state, self.accept_states, trans,
                    self.cols, inp, blank)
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

    # ── display helpers ──────────────────────────────────────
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
            if self.tape_w and configs:
                # Show tape with most-probable head position
                best = max(configs, key=lambda k: abs(configs[k]) ** 2)
                best_st, best_hd = best
                tape_len = max(hd for st, hd in configs) + 2
                tape_len = max(tape_len, 5)
                cells = ["\u22a2"] + [self.inp.text()[i] if i < len(self.inp.text()) else BLANK
                                      for i in range(tape_len - 2)] + ["\u22a3"]
                if 0 <= best_hd < len(cells):
                    self.tape_w.set_tape(cells, best_hd)

    def _show_result(self):
        ok, msg = self._sim_ok, self._sim_msg
        if ok:
            self.result.setText(f"\u2713 ACCEPTED \u2014 {msg}")
            self.result.setStyleSheet("color:#a6e3a1;font-weight:bold;font-size:13px;")
        else:
            self.result.setText(f"\u2717 REJECTED \u2014 {msg}")
            self.result.setStyleSheet("color:#f38ba8;font-weight:bold;font-size:13px;")

    # ═══════════════════════════════════════════════════════════
    #  Serialization helpers (used by MainWindow save/load)
    # ═══════════════════════════════════════════════════════════
    def to_dict(self):
        """Serialize this tab's automaton to a plain dict."""
        trans = self._read_trans()
        return {
            "type": self.atype,
            "states": {n: (s.x, s.y) for n, s in self.states.items()},
            "start": self.start_state,
            "accept": sorted(self.accept_states),
            "reject": sorted(self.reject_states),
            "nonhalt": sorted(self.nonhalting_states),
            "trans": trans,
            "input": self.inp.text(),
        }

    def from_dict(self, d):
        """Load automaton from a plain dict."""
        self._reset()
        self.states.clear()
        self.accept_states.clear()
        self.reject_states.clear()
        self.nonhalting_states.clear()
        self.start_state = None
        for name, (x, y) in d.get("states", {}).items():
            self.states[name] = AState(name, x, y)
        self.start_state = d.get("start")
        self.accept_states = set(d.get("accept", []))
        self.reject_states = set(d.get("reject", []))
        self.nonhalting_states = set(d.get("nonhalt", []))
        self.ttable.setRowCount(0)
        self.ttable.blockSignals(True)
        for row in d.get("trans", []):
            r = self.ttable.rowCount()
            self.ttable.insertRow(r)
            for c, col in enumerate(self.cols):
                val = row.get(col, "")
                self.ttable.setItem(r, c, QTableWidgetItem(str(val)))
        self.ttable.blockSignals(False)
        self.inp.setText(d.get("input", ""))
        self._sync_canvas()
        self._refresh_list()