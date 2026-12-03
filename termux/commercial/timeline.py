"""Turn plan.txt (events tied to words) into a list of timed events.

Each line looks like:   on "Stop": scene monitor
The quoted words are found in the recording, in order, each one after the previous line's words,
so a word said several times ("clips") always lands on the right one. A line whose words can't be
found (D.P. changed the wording) is skipped with a warning, and the video still renders.
"""
import re
from collections import namedtuple

from .words import norm

Event = namedtuple("Event", "t kind args")

LINE = re.compile(r'^on\s+"([^"]+)"\s*:\s*(\w+)\s*(.*)$')
ARGS = {  # kind -> converters for its arguments
    "scene": (str,),
    "gesture": (str, str, float),
    "glow": (float,),
    "push_until": (),
}
CHOICES = {"scene": {0: {"bedroom", "monitor", "closing"}},
           "gesture": {0: {"left", "right", "both"}, 1: {"out", "raise", "point", "across", "rest"}}}


def _find(phrase, tokens, start):
    want = [norm(t) for t in phrase.split()]
    want = [w for w in want if w]
    for i in range(start, len(tokens) - len(want) + 1):
        if tokens[i:i + len(want)] == want:
            return i
    return None


def load_plan(text, words):
    tokens = [norm(w.text) for w in words]
    events, warnings = [], []
    pos, last_phrase, last_idx = 0, None, None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#")[0].strip()
        if not line:
            continue
        m = LINE.match(line)
        if not m:
            warnings.append(f'plan.txt line {n} doesn\'t look right (skipped): {raw.strip()}')
            continue
        phrase, kind, rest = m.group(1), m.group(2).lower(), m.group(3).split()
        if kind not in ARGS or len(rest) != len(ARGS[kind]):
            warnings.append(f"plan.txt line {n}: don't understand '{kind} {' '.join(rest)}' (skipped)")
            continue
        try:
            args = tuple(conv(v.lower() if conv is str else v) for conv, v in zip(ARGS[kind], rest))
        except ValueError:
            warnings.append(f"plan.txt line {n}: a number is needed in '{line}' (skipped)")
            continue
        bad = [a for i, a in enumerate(args) if i in CHOICES.get(kind, {}) and a not in CHOICES[kind][i]]
        if bad:
            warnings.append(f"plan.txt line {n}: '{bad[0]}' isn't an option (skipped)")
            continue
        idx = last_idx if phrase == last_phrase else _find(phrase, tokens, pos)
        if idx is None:
            warnings.append(f'plan.txt line {n}: the words "{phrase}" aren\'t in script.txt '
                            f'(or not after the line before it), so this line is skipped')
            continue
        events.append(Event(words[idx].start, kind, args))
        pos, last_phrase, last_idx = idx + len([t for t in phrase.split() if norm(t)]), phrase, idx
    events.sort(key=lambda e: e.t)
    return events, warnings
