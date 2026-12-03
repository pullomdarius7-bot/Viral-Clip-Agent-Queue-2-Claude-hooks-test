"""Word timings: when each word of the script is spoken in D.P.'s recording.

Plain English:
  1. Ask Groq (free speech-to-text, the same service the clip agent uses) for every word it hears
     and the second it starts and ends. The answer is saved next to the recording
     ("<name>.words.json"), so re-renders don't need the internet.
  2. Line those heard words up with the script. Captions always use the SCRIPT's spelling,
     so a mishearing ("clips" for "CLIPS", "viral clip agents") never reaches the screen.
     A skipped word gets a time squeezed in between its neighbours; extra words ("uh") are dropped.
"""
import difflib
import json
import os
import re
import urllib.error
import urllib.request
import uuid
from collections import namedtuple

Word = namedtuple("Word", "text start end")

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MODEL = "whisper-large-v3-turbo"


class SetupError(Exception):
    """A problem D.P. can fix himself; the message is shown to him as-is."""


def norm(token):
    return re.sub(r"[^a-z0-9]", "", token.lower())


def cache_path(audio_path):
    folder, name = os.path.split(os.path.abspath(audio_path))
    return os.path.join(folder, os.path.splitext(name)[0] + ".words.json")


def _transcribe(audio_path):
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        raise SetupError(
            "No Groq key found. In Termux run:  export GROQ_API_KEY=your_key_here\n"
            "(or add that line to ~/.bashrc so it's always set), then run this again.")
    boundary = uuid.uuid4().hex
    with open(audio_path, "rb") as fh:
        audio = fh.read()
    parts = []
    for name, value in [("model", MODEL), ("response_format", "verbose_json"),
                        ("timestamp_granularities[]", "word"), ("language", "en")]:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
                  f'filename="{os.path.basename(audio_path)}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode())
    body = b"".join(parts) + audio + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(GROQ_URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "viral-clip-commercial/1.0"})  # Groq's firewall blocks Python's default User-Agent
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise SetupError("Groq said the key isn't valid. Check GROQ_API_KEY in Termux.")
        raise SetupError(f"Groq couldn't read the recording (error {e.code}). Try again in a minute.")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise SetupError("Couldn't reach Groq. Check your internet connection and run this again.")
    return [[w["word"].strip(), float(w["start"]), float(w["end"])] for w in data.get("words", [])]


def snap_to_script(heard, script):
    """One timed Word per script word, spelled exactly like the script."""
    tokens = script.split()
    if not heard:
        return [Word(t, 0.0, 0.0) for t in tokens]
    a = [norm(t) for t in tokens]
    b = [norm(w.text) for w in heard]
    times = [None] * len(tokens)
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n):
            times[i + k] = (heard[j + k].start, heard[j + k].end)
    # squeeze unmatched script words in between their timed neighbours
    i = 0
    while i < len(tokens):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(tokens) and times[j] is None:
            j += 1
        left = times[i - 1][1] if i > 0 else (times[j][0] if j < len(tokens) else 0.0)
        right = times[j][0] if j < len(tokens) else left + 0.3 * (j - i)
        step = max(0.0, right - left) / (j - i)
        for k in range(i, j):
            s = left + step * (k - i)
            times[k] = (s, s + step)
        i = j
    return [Word(t, s, e) for t, (s, e) in zip(tokens, times)]


def _fingerprint(audio_path):
    st = os.stat(audio_path)
    return [st.st_size, int(st.st_mtime)]


def _coverage(raw, script):
    """Share of the script's words that Groq actually heard."""
    a = [norm(t) for t in script.split()]
    b = [norm(r[0]) for r in raw]
    hit = sum(n for _, _, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
    return hit / max(1, len(a))


def _transcribe_in_slices(audio_path, transcribe=None, slice_len=12.0, step=10.0):
    """Whisper sometimes skips most of a recording it gets in one piece; short slices it hears reliably.
    Slices overlap by (slice_len - step) seconds so no word is cut in half; each word is kept once,
    from the slice whose own [start, start + step) window it falls in."""
    import subprocess
    import tempfile
    transcribe = transcribe or _transcribe
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          audio_path], capture_output=True, text=True).stdout.strip()
    duration = float(out or 0)
    words, t0 = [], 0.0
    with tempfile.TemporaryDirectory() as tmp:
        while t0 < duration:
            piece = os.path.join(tmp, f"slice{int(t0)}.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.2f}", "-t", f"{slice_len:.2f}",
                            "-i", audio_path, "-ac", "1", "-ar", "16000", piece], check=True)
            last = t0 + step >= duration
            for text, s, e in transcribe(piece):
                s, e = s + t0, e + t0
                if t0 <= s < (duration if last else t0 + step):
                    words.append([text, s, e])
            t0 += step
    return words


def get_words(audio_path, script, source=None):
    """Timed script words for audio_path. The Groq answer is cached next to `source` (the original
    recording; defaults to audio_path) and refreshed automatically when that recording changes."""
    source = source or audio_path
    path = cache_path(source)
    stamp = _fingerprint(source) + ([os.path.basename(audio_path)] if source != audio_path else [])
    raw = None
    if os.path.isfile(path):
        with open(path) as fh:
            cached = json.load(fh)
        if isinstance(cached, list):                       # hand-made / older cache: trust it
            raw = cached
        elif cached.get("source") == stamp:
            raw = cached["words"]
    if raw is None:
        raw = _transcribe(audio_path)
        if _coverage(raw, script) < 0.6:                   # Whisper skipped chunks: ask again in short slices
            sliced = _transcribe_in_slices(audio_path)
            if _coverage(sliced, script) > _coverage(raw, script):
                raw = sliced
        if not raw:
            raise SetupError(f"Groq didn't hear any words in {os.path.basename(source)}. "
                             "Is it the right recording, and can you hear your voice when you play it?")
        with open(path, "w") as fh:
            json.dump({"source": stamp, "words": raw}, fh)
    return snap_to_script([Word(*r) for r in raw], script)
