"""
Automata Theory Visualizer — shared constants, metadata, and utilities.
"""

R = 28          # state-circle radius
ARROW = 10      # arrowhead size
BLANK = "☐"     # TM blank symbol

CAT_META = {
    "DFA":  ("#f38ba8", "🔴", "Deterministic FA — one transition per (state, symbol). Accepts regular languages."),
    "NFA":  ("#fab387", "🟠", "Nondeterministic FA — multiple transitions + ε allowed. Accepts regular languages."),
    "2DFA": ("#f9e2af", "🟡", "Two-Way DFA — head moves L/R on read-only tape. Accepts regular languages."),
    "QFA":  ("#cba6f7", "🟣", "Quantum FA — superposition with complex amplitudes, measure-per-symbol."),
    "2QFA": ("#89b4fa", "🔵", "Two-Way QFA — quantum superposition + two-way head movement."),
    "TM":   ("#a6e3a1", "🟢", "Turing Machine — read/write on unlimited tape. Accepts r.e. languages."),
}

AUTOMATON_COLS = {
    "DFA":  ["From", "Symbol", "To"],
    "NFA":  ["From", "Symbol", "To"],
    "2DFA": ["From", "Symbol", "To", "Dir"],
    "QFA":  ["From", "Symbol", "To", "Amplitude"],
    "2QFA": ["From", "Symbol", "To", "Dir", "Ampl"],
    "TM":   ["From", "Read", "To", "Write", "Dir"],
}

HAS_TAPE = {"2DFA", "2QFA", "TM"}
HAS_QUANTUM = {"QFA", "2QFA"}


def parse_amp(s):
    """Parse a complex amplitude string like '0.7071', '1/√2', '0.5+0.5j'."""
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
    """Lightweight container for an automaton state's name and canvas position."""
    def __init__(self, name, x=0.0, y=0.0):
        self.name = name
        self.x = float(x)
        self.y = float(y)