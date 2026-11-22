"""
Main application window with tab bar, menus, save/load/export.
"""

import json

from PySide6.QtWidgets import (
    QMainWindow, QTabWidget, QFileDialog, QMessageBox,
)
from PySide6.QtGui import QKeySequence, QShortcut, QPixmap
from PySide6.QtCore import Qt

from constants import CAT_META
from automaton_tab import AutomatonTab


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(
            "Automata Theory Visualizer — DFA · NFA · 2DFA · QFA · 2QFA · TM"
        )
        self.setMinimumSize(1100, 750)
        self.resize(1280, 820)

        # ── tabs ──────────────────────────────────────────────
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        for atype in CAT_META:
            color, emoji, desc = CAT_META[atype]
            tab = AutomatonTab(atype)
            self.tabs.addTab(tab, f"{emoji} {atype}")
        self.setCentralWidget(self.tabs)

        # ── menu bar ─────────────────────────────────────────
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&File")

        save_act = file_menu.addAction("&Save…")
        save_act.setShortcut(QKeySequence.Save)
        save_act.triggered.connect(self._save)

        load_act = file_menu.addAction("&Open…")
        load_act.setShortcut(QKeySequence.Open)
        load_act.triggered.connect(self._load)

        file_menu.addSeparator()

        export_act = file_menu.addAction("Export &PNG…")
        export_act.triggered.connect(self._export_png)

        file_menu.addSeparator()

        quit_act = file_menu.addAction("&Quit")
        quit_act.setShortcut(QKeySequence.Quit)
        quit_act.triggered.connect(self.close)

        # ── status bar ───────────────────────────────────────
        self.statusBar().showMessage("Ready")

        # ── dark palette ─────────────────────────────────────
        self._apply_dark_theme()

    # ── current tab helper ───────────────────────────────────
    def _current_tab(self):
        return self.tabs.currentWidget()

    # ── file actions ─────────────────────────────────────────
    def _save(self):
        tab = self._current_tab()
        if not tab:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Automaton", "", "JSON Files (*.json);;All Files (*)"
        )
        if not path:
            return
        try:
            data = tab.to_dict()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self.statusBar().showMessage(f"Saved to {path}", 3000)
        except Exception as ex:
            QMessageBox.critical(self, "Save Error", str(ex))

    def _load(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Automaton", "", "JSON Files (*.json);;All Files (*)"
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            atype = data.get("type", "DFA")
            # Switch to the matching tab
            for i in range(self.tabs.count()):
                tab = self.tabs.widget(i)
                if tab.atype == atype:
                    self.tabs.setCurrentIndex(i)
                    tab.from_dict(data)
                    self.statusBar().showMessage(f"Loaded from {path}", 3000)
                    return
            QMessageBox.warning(self, "Load Error", f"Unknown type: {atype}")
        except Exception as ex:
            QMessageBox.critical(self, "Load Error", str(ex))

    def _export_png(self):
        tab = self._current_tab()
        if not tab:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export PNG", "", "PNG Files (*.png);;All Files (*)"
        )
        if not path:
            return
        try:
            canvas = tab.canvas
            pixmap = QPixmap(canvas.size())
            pixmap.fill()
            canvas.render(pixmap)
            pixmap.save(path, "PNG")
            self.statusBar().showMessage(f"Exported to {path}", 3000)
        except Exception as ex:
            QMessageBox.critical(self, "Export Error", str(ex))

    # ── theme ────────────────────────────────────────────────
    def _apply_dark_theme(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #1e1e2e; color: #cdd6f4; }
            QTabWidget::pane { border: 1px solid #313244; }
            QTabBar::tab {
                background: #181825; color: #bac2de; padding: 6px 14px;
                border: 1px solid #313244; border-bottom: none;
                border-top-left-radius: 6px; border-top-right-radius: 6px;
            }
            QTabBar::tab:selected { background: #1e1e2e; color: #cdd6f4; }
            QTabBar::tab:hover { background: #313244; }
            QGroupBox {
                border: 1px solid #313244; border-radius: 6px;
                margin-top: 10px; padding-top: 14px;
                color: #cba6f7; font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 10px; padding: 0 4px;
            }
            QLineEdit, QComboBox, QSpinBox {
                background: #313244; color: #cdd6f4; border: 1px solid #45475a;
                border-radius: 4px; padding: 3px 6px;
            }
            QPushButton {
                background: #313244; color: #cdd6f4; border: 1px solid #45475a;
                border-radius: 4px; padding: 4px 10px;
            }
            QPushButton:hover { background: #45475a; }
            QPushButton:pressed { background: #585b70; }
            QTableWidget {
                background: #181825; color: #cdd6f4; gridline-color: #313244;
                border: 1px solid #313244;
            }
            QHeaderView::section {
                background: #313244; color: #cba6f7; padding: 3px;
                border: 1px solid #45475a;
            }
            QListWidget {
                background: #181825; color: #cdd6f4; border: 1px solid #313244;
            }
            QListWidget::item:selected { background: #45475a; }
            QSlider::groove:horizontal {
                height: 6px; background: #313244; border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #cba6f7; width: 14px; margin: -4px 0;
                border-radius: 7px;
            }
            QMenuBar { background: #181825; color: #cdd6f4; }
            QMenuBar::item:selected { background: #313244; }
            QMenu { background: #1e1e2e; color: #cdd6f4; border: 1px solid #313244; }
            QMenu::item:selected { background: #45475a; }
            QStatusBar { background: #181825; color: #6c7086; }
            QScrollBar:vertical {
                background: #181825; width: 10px;
            }
            QScrollBar::handle:vertical {
                background: #45475a; border-radius: 5px; min-height: 20px;
            }
            QSplitter::handle { background: #313244; }
        """)