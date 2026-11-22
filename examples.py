"""
Built-in example automata for each machine type.
"""

from constants import BLANK


def get_examples(atype):
    """Return a list of example dicts for the given automaton type."""
    E = []
    if atype == "DFA":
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

    elif atype == "NFA":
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

    elif atype == "2DFA":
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

    elif atype == "QFA":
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

    elif atype == "2QFA":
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

    elif atype == "TM":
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