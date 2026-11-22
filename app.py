#!/usr/bin/env python3
"""
Automata Theory Visualizer — DFA · NFA · 2DFA · QFA · 2QFA · TM
Entry point.
"""

import sys

from PySide6.QtWidgets import QApplication
from main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Automata Theory Visualizer")
    app.setStyle("Fusion")

    win = MainWindow()
    win.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()