"""
Simulation engines for classical automata: DFA, NFA, 2DFA, TM.

Each function returns (ok: bool, path: list, msg: str).
"""

from collections import defaultdict
from constants import BLANK


def sim_dfa(start_state, accept_states, trans, cols, inp):
    """Simulate a Deterministic Finite Automaton."""
    if not start_state:
        return False, [], "No start state"
    cur = start_state
    path = [cur]
    for sym in inp:
        found = False
        for t in trans:
            if t[cols[0]] == cur and t[cols[1]] == sym:
                cur = t[cols[2]]
                found = True
                break
        if not found:
            return False, path, f"Stuck at {cur} on '{sym}'"
        path.append(cur)
    ok = cur in accept_states
    return ok, path, "Accepted" if ok else f"Rejected (ended at {cur})"


def sim_nfa(start_state, accept_states, trans, cols, inp):
    """Simulate a Nondeterministic Finite Automaton (with ε-transitions)."""
    if not start_state:
        return False, [], "No start state"

    def eps_closure(ss):
        cl = set(ss)
        stk = list(ss)
        while stk:
            s = stk.pop()
            for t in trans:
                if t[cols[0]] == s and t[cols[1]] in ("\u03b5", ""):
                    ns = t[cols[2]]
                    if ns not in cl:
                        cl.add(ns)
                        stk.append(ns)
        return frozenset(cl)

    cur = eps_closure({start_state})
    path = [cur]
    for sym in inp:
        nxt = set()
        for s in cur:
            for t in trans:
                if t[cols[0]] == s and t[cols[1]] == sym:
                    nxt.add(t[cols[2]])
        cur = eps_closure(nxt)
        if not cur:
            return False, path, f"No transition on '{sym}'"
        path.append(cur)
    ok = bool(cur & accept_states)
    return ok, path, "Accepted" if ok else "Rejected"


def sim_2dfa(start_state, accept_states, trans, cols, inp, max_steps=500):
    """Simulate a Two-Way Deterministic Finite Automaton."""
    if not start_state:
        return False, [], "No start state"
    tape = ["\u22a2"] + list(inp) + ["\u22a3"]
    head = 1
    cur = start_state
    path = [(cur, head, tape[:])]
    for _ in range(max_steps):
        sym = tape[head] if 0 <= head < len(tape) else "\u22a3"
        found = False
        for t in trans:
            if t[cols[0]] == cur and t[cols[1]] == sym:
                cur = t[cols[2]]
                d = t.get("Dir", "R")
                head += 1 if d == "R" else -1
                found = True
                break
        if not found:
            return False, path, f"Stuck at {cur} on '{sym}'"
        path.append((cur, head, tape[:]))
        if cur in accept_states:
            return True, path, "Accepted"
        if head < 0 or head >= len(tape):
            return False, path, "Head out of bounds"
    return False, path, "Max steps exceeded"


def sim_tm(start_state, accept_states, trans, cols, inp, blank=BLANK, max_steps=1000):
    """Simulate a Turing Machine."""
    if not start_state:
        return False, [], "No start state"
    tape = {}
    for i, c in enumerate(inp):
        tape[i] = c

    def read_tape(pos):
        return tape.get(pos, blank)

    head = 0
    cur = start_state
    path = [(cur, head, dict(tape))]
    for _ in range(max_steps):
        sym = read_tape(head)
        found = False
        for t in trans:
            if t[cols[0]] == cur and t[cols[1]] == sym:
                cur = t[cols[2]]
                tape[head] = t.get("Write", sym)
                d = t.get("Dir", "R")
                head += 1 if d == "R" else -1
                found = True
                break
        if not found:
            return False, path, f"Stuck at {cur} on '{sym}'"
        path.append((cur, head, dict(tape)))
        if cur in accept_states:
            return True, path, "Accepted"
    return False, path, "Max steps exceeded"