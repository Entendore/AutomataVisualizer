"""
Simulation engines for quantum automata: QFA (measure-many) and 2QFA.

Each function returns (ok: bool, path: list, msg: str).
"""

import math
import cmath
from collections import defaultdict
from constants import parse_amp


def sim_qfa(start_state, accept_states, reject_states,
            nonhalting_states, state_names, trans, cols, inp,
            max_steps=500):
    """Simulate a Measure-Once/Measure-Many Quantum Finite Automaton.

    Path entries: (amplitudes_list, cumulative_accept_probability)
    """
    if not start_state:
        return False, [], "No start state"

    sl = list(state_names)
    n = len(sl)
    idx = {s: i for i, s in enumerate(sl)}

    psi = [0j] * n
    if start_state in idx:
        psi[idx[start_state]] = 1.0 + 0j

    pa = 0.0                      # cumulative accept probability
    path = [(psi[:], pa)]

    for sym in inp:
        # Build unitary for this symbol
        U = [[0j] * n for _ in range(n)]
        has_t = False
        for t in trans:
            if t[cols[1]] == sym:
                fr, to = t[cols[0]], t[cols[2]]
                amp = parse_amp(t.get("Amplitude", "1"))
                if fr in idx and to in idx:
                    U[idx[to]][idx[fr]] += amp
                    has_t = True
        if not has_t:              # identity if no transitions
            for i in range(n):
                U[i][i] = 1.0 + 0j

        # Apply U
        new_psi = [0j] * n
        for i in range(n):
            for j in range(n):
                new_psi[i] += U[i][j] * psi[j]
        psi = new_psi

        # Measure subspaces
        acc_p = sum(abs(psi[idx[s]]) ** 2 for s in accept_states if s in idx)
        rej_p = sum(abs(psi[idx[s]]) ** 2 for s in reject_states if s in idx)
        nh_p  = sum(abs(psi[idx[s]]) ** 2 for s in nonhalting_states if s in idx)
        tot   = acc_p + rej_p + nh_p

        if tot > 1e-10:
            pa += acc_p * (1 - pa)
            if nh_p > 1e-10:
                for s in sl:
                    if s in nonhalting_states and s in idx:
                        psi[idx[s]] /= math.sqrt(nh_p / tot)
                    elif s in idx:
                        psi[idx[s]] = 0j

        path.append((psi[:], pa))

    # Final measurement after all input consumed
    fa = sum(abs(psi[idx[s]]) ** 2 for s in accept_states if s in idx)
    total = pa + fa * (1 - pa)
    ok = total > 0.5
    return ok, path, f"P(accept) = {total:.4f}"


def sim_2qfa(start_state, accept_states, reject_states,
             nonhalting_states, state_names, trans, cols, inp,
             max_steps=200):
    """Simulate a Two-Way Quantum Finite Automaton (step-based tape model).

    Path entries: (configs_dict, cumulative_accept_probability)
    where configs_dict maps (state_name, head_pos) → complex amplitude
    """
    if not start_state:
        return False, [], "No start state"

    tape = ["\u22a2"] + list(inp) + ["\u22a3"]

    # configurations: (state, head) → amplitude
    configs = defaultdict(complex)
    configs[(start_state, 1)] = 1.0 + 0j
    pa = 0.0
    path = [(dict(configs), pa)]

    for _ in range(max_steps):
        if not configs:
            break

        new_configs = defaultdict(complex)
        for (st, hd), amp in configs.items():
            if abs(amp) < 1e-12:
                continue
            sym = tape[hd] if 0 <= hd < len(tape) else "\u22a3"
            for t in trans:
                if t[cols[0]] == st and t[cols[1]] == sym:
                    to_st = t[cols[2]]
                    direction = t.get("Dir", "R")
                    amplitude = parse_amp(t.get("Ampl", "1"))
                    new_hd = hd + (1 if direction == "R" else -1)
                    new_configs[(to_st, new_hd)] += amp * amplitude

        # Measure subspaces
        acc_p = sum(abs(a) ** 2 for (s, h), a in new_configs.items()
                    if s in accept_states)
        rej_p = sum(abs(a) ** 2 for (s, h), a in new_configs.items()
                    if s in reject_states)
        nh_configs = defaultdict(complex)
        for (s, h), a in new_configs.items():
            if s in nonhalting_states:
                nh_configs[(s, h)] += a
        nh_p = sum(abs(a) ** 2 for a in nh_configs.values())

        pa += acc_p * (1 - pa)

        if nh_p > 1e-10:
            norm = math.sqrt(nh_p)
            configs = defaultdict(complex)
            for (s, h), a in nh_configs.items():
                configs[(s, h)] = a / norm
        else:
            configs = defaultdict(complex)

        path.append((dict(configs), pa))

        if nh_p < 1e-10:
            break

    # Final measurement
    fa = sum(abs(a) ** 2 for (s, h), a in configs.items()
             if s in accept_states)
    total = pa + fa * (1 - pa)
    ok = total > 0.5
    return ok, path, f"P(accept) = {total:.4f}"