"""Clean up D.P.'s voice recording so it sounds right on TikTok / Reels / Shorts.

Plain English, in order:
  1. Trim:      cut the dead air (and the record-button tap) before the first word and after the last;
                once Groq has found the words, the video starts a quarter second before the first one.
  2. Rumble:    cut the low hum/rumble under 80 Hz (fans, traffic, mains hum).
  3. Noise:     reduce steady background hiss, and gently lower the room sound between words.
  4. EQ:        less "boxy" mud around 200 Hz, a little more clarity around 3 kHz, a touch of air up top.
  5. Evening:   a gentle compressor so quiet and loud words sit closer together.
  6. Loudness:  raise the whole clip evenly to -14 LUFS (what the apps play at) with a limiter so
                nothing ever clips.
The result is saved next to the recording as "<name>.clean.wav" and reused until the recording changes.
"""
import os
import re
import subprocess

TARGET_LUFS = -14.0
PAD_START = 0.15        # seconds kept before the first word
PAD_END = 0.40          # seconds kept after the last word
MIN_SPEECH = 0.35       # a sound shorter than this at the start/end (a tap, a click) isn't speech
LEAD_IN = 0.25          # once the words are known: seconds kept before the first word (cuts a breath in)
TAIL = 0.5              # ...and after the last word

TONE = ("highpass=f=80,"
        "afftdn=nr=15:nf=-58:tn=1,"
        "agate=threshold=0.004:ratio=2:range=0.3:attack=5:release=150,"
        "equalizer=f=200:t=q:w=1:g=-3,"
        "equalizer=f=3200:t=q:w=1.2:g=3,"
        "highshelf=f=9000:g=1.5,"
        "acompressor=threshold=-22dB:ratio=3:attack=8:release=120:makeup=2")


class AudioError(Exception):
    """Shown to D.P. as-is."""


def _ffmpeg(args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin"] + args, capture_output=True, text=True)
    if r.returncode != 0:
        raise AudioError("ffmpeg couldn't read the recording:\n" + r.stderr.strip()[-400:])
    return r.stderr


def speech_span(silences, duration, min_speech=MIN_SPEECH):
    """(first-word start, last-word end) from a list of (start, end) silences."""
    talk, t = [], 0.0
    for s, e in sorted(silences):
        if s > t:
            talk.append((t, s))
        t = max(t, e)
    if t < duration:
        talk.append((t, duration))
    real = [seg for seg in talk if seg[1] - seg[0] >= min_speech]
    if not real:
        return 0.0, duration
    return real[0][0], real[-1][1]


def tighten(words, duration):
    """(start, end) of the part of the voice the video uses: from just before the first word to just
    after the last one, so the hook lands in the first split second and the ending loops cleanly."""
    return max(0.0, words[0].start - LEAD_IN), min(duration, words[-1].end + TAIL)


def _duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        raise AudioError(f"Couldn't read the length of {os.path.basename(path)}. Is it an audio file?")


def _silences(src):
    peak = re.search(r"max_volume: (-?[\d.]+) dB", _ffmpeg(["-i", src, "-af", "volumedetect", "-f", "null", "-"]))
    threshold = (float(peak.group(1)) if peak else 0.0) - 36       # "silence" = 36 dB under the loudest word
    log = _ffmpeg(["-i", src, "-af", f"highpass=f=150,highpass=f=150,lowpass=f=4000,silencedetect=n={threshold:.1f}dB:d=0.25",
                   "-f", "null", "-"])
    starts = [float(v) for v in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(v) for v in re.findall(r"silence_end: (-?[\d.]+)", log)]
    return list(zip(starts, ends + [float("inf")] * (len(starts) - len(ends))))


def clean_voice(src, dst):
    """Write the cleaned-up voice to dst (mono 48 kHz WAV) and return dst. Skips the work if dst is newer."""
    if os.path.isfile(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
        return dst
    duration = _duration(src)
    start, end = speech_span(_silences(src), duration)
    start, end = max(0.0, start - PAD_START), min(duration, end + PAD_END)
    pre = (f"atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS,"
           f"aresample=48000,aformat=channel_layouts=mono,{TONE}")
    measured = re.findall(r"^\s+I:\s+(-?[\d.]+) LUFS", _ffmpeg(["-i", src, "-af", pre + ",ebur128=framelog=quiet",
                                                                  "-f", "null", "-"]), re.M)
    gain = TARGET_LUFS - float(measured[-1]) if measured and float(measured[-1]) > -70 else 0.0
    tmp = dst + ".part.wav"
    _ffmpeg(["-y", "-i", src, "-af",
             f"{pre},volume={gain:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=false,"
             "afade=t=in:d=0.08,areverse,afade=t=in:d=0.3,areverse",
             "-ar", "48000", "-c:a", "pcm_s16le", tmp])
    os.replace(tmp, dst)
    return dst
