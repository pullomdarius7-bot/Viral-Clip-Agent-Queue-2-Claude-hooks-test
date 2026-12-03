import json

import pytest

from commercial import words as W
from commercial.words import Word


def heard(*pairs):
    return [Word(t, s, s + 0.3) for t, s in pairs]


def test_snap_fixes_spelling():
    out = W.snap_to_script(heard(("dm", 0.0), ("me", 0.4), ("clips", 0.8)), 'DM me "CLIPS"')
    assert [w.text for w in out] == ["DM", "me", '"CLIPS"']
    assert [w.start for w in out] == [0.0, 0.4, 0.8]


def test_snap_handles_skipped_word():
    out = W.snap_to_script(heard(("a", 0.0), ("b", 1.0), ("d", 3.0)), "a b c d")
    assert [w.text for w in out] == ["a", "b", "c", "d"]
    c = out[2]
    assert out[1].end <= c.start < c.end <= out[3].start


def test_snap_handles_extra_word():
    out = W.snap_to_script(heard(("a", 0), ("uh", 1), ("b", 2), ("c", 3), ("d", 4)), "a b c d")
    assert [w.text for w in out] == ["a", "b", "c", "d"]
    assert out[1].start == 2


def test_cache_used_offline(tmp_path, monkeypatch):
    audio = tmp_path / "My Voice.m4a"
    audio.write_bytes(b"x")
    (tmp_path / "My Voice.words.json").write_text(json.dumps([["hello", 0.1, 0.4], ["there", 0.5, 0.9]]))

    def boom(*a, **k):
        raise AssertionError("network used")
    monkeypatch.setattr(W.urllib.request, "urlopen", boom)
    out = W.get_words(str(audio), "Hello there.")
    assert [w.text for w in out] == ["Hello", "there."]


def test_missing_key_message(tmp_path, monkeypatch):
    audio = tmp_path / "voice.m4a"
    audio.write_bytes(b"x")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(W.SetupError) as e:
        W.get_words(str(audio), "hi")
    assert "GROQ_API_KEY" in str(e.value)


def test_request_sets_custom_user_agent(tmp_path, monkeypatch):
    # Groq's firewall blocks Python's default "Python-urllib" User-Agent (error 1010)
    audio = tmp_path / "voice.m4a"
    audio.write_bytes(b"x")
    monkeypatch.setenv("GROQ_API_KEY", "k")
    seen = {}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, *a):
            return b'{"words": [{"word": "hi", "start": 0.1, "end": 0.3}]}'

    def fake(req, timeout=None):
        seen["ua"] = req.get_header("User-agent")
        return Resp()
    monkeypatch.setattr(W.urllib.request, "urlopen", fake)
    W.get_words(str(audio), "hi")
    assert seen["ua"] and not seen["ua"].startswith("Python-urllib")
