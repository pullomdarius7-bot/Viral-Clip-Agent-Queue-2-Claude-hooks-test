import os

from commercial.timeline import load_plan
from commercial.words import Word

TERMUX = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fake_words(text):
    return [Word(t, i * 0.5, i * 0.5 + 0.4) for i, t in enumerate(text.split())]


def test_anchor_resolves_in_order():
    words = fake_words('zero clips posted DM me "CLIPS" now Three clips. done')
    plan = 'on "zero clips": glow 1\non "CLIPS": glow 1\non "Three clips": glow 1\n'
    events, warnings = load_plan(plan, words)
    assert warnings == []
    assert [e.t for e in events] == [0.0, 2.5, 3.5]


def test_same_anchor_twice_gives_same_time():
    words = fake_words("hello Stop now")
    events, warnings = load_plan('on "Stop": scene monitor\non "Stop": gesture both raise 1\n', words)
    assert warnings == [] and [e.t for e in events] == [0.5, 0.5]


def test_missing_anchor_warns_and_skips():
    events, warnings = load_plan('on "banana": glow 1\n', fake_words("a b c"))
    assert events == [] and len(warnings) == 1 and "banana" in warnings[0]


def test_bad_line_reports_line_number():
    events, warnings = load_plan('on "Stop" scene monitor\n', fake_words("Stop"))
    assert events == [] and "line 1" in warnings[0]


def test_event_args_are_typed():
    events, _ = load_plan('on "a": gesture left point 1.5\n', fake_words("a"))
    assert events[0].kind == "gesture" and events[0].args == ("left", "point", 1.5)


def test_shipped_plan_resolves_fully():
    script = open(os.path.join(TERMUX, "script.txt")).read()
    plan = open(os.path.join(TERMUX, "plan.txt")).read()
    events, warnings = load_plan(plan, fake_words(script))
    assert warnings == []
    kinds = [e.kind for e in events]
    assert kinds.count("scene") == 3 and "push_until" in kinds and "glow" in kinds


def test_missing_anchor_warning_points_at_script_txt():
    _, warnings = load_plan('on "banana": glow 1\n', fake_words("a b c"))
    assert "script.txt" in warnings[0]
