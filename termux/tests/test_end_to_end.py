import json
import os
import subprocess
import sys

TERMUX = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(TERMUX, "make_commercial.py")


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name:format=duration",
                          "-of", "json", path], capture_output=True, text=True).stdout
    data = json.loads(out)
    return {s["codec_name"] for s in data["streams"]}, float(data["format"]["duration"])


def make_voice(folder, seconds):
    voice = os.path.join(folder, "my voice.m4a")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=200:d={seconds}", voice], check=True)
    words = [[w, 0.2 + i * 0.4, 0.5 + i * 0.4] for i, w in enumerate("Podcasters, streamers: hours of content and".split())]
    with open(os.path.join(folder, "my voice.words.json"), "w") as fh:
        json.dump(words, fh)
    return voice


def run(args, cwd):
    env = dict(os.environ)
    env.pop("GROQ_API_KEY", None)        # the cached timings must be enough
    return subprocess.run([sys.executable, TOOL] + args, cwd=cwd, capture_output=True, text=True, env=env)


def test_renders_short_video(tmp_path):
    voice = make_voice(str(tmp_path), 2.5)
    r = run(["--voice", voice, "--size", "270x480"], str(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    codecs, dur = probe(str(tmp_path / "commercial.mp4"))
    assert codecs == {"h264", "aac"}
    assert abs(dur - (2.5 + 0.7)) < 0.2


def test_preview_limits_length(tmp_path):
    voice = make_voice(str(tmp_path), 4.0)
    r = run(["--voice", voice, "--size", "270x480", "--preview", "1.5", "--out", "p.mp4"], str(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert abs(probe(str(tmp_path / "p.mp4"))[1] - 1.5) < 0.2


def test_missing_voice_is_plain_message(tmp_path):
    r = run(["--voice", "nope.m4a"], str(tmp_path))
    assert r.returncode == 1 and "nope.m4a" in r.stdout + r.stderr and "Traceback" not in r.stderr
