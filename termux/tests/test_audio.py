"""Voice clean-up: trim dead air, cut rumble/noise, EQ, even loudness for Reels/Shorts/TikTok."""
import json
import os
import subprocess

import pytest

from commercial import audio as A


def test_speech_span_skips_record_button_tap_and_dead_air():
    # silences measured on D.P.'s real take: a tap at 0.5 s, talking from 2.84 s to 31.79 s
    sil = [(0.0, 0.518), (0.7175, 1.0957), (1.1335, 2.8404), (18.84, 19.24), (31.785, 33.498)]
    assert A.speech_span(sil, 33.55) == pytest.approx((2.8404, 31.785))


def test_speech_span_with_no_silence_keeps_everything():
    assert A.speech_span([], 5.0) == (0.0, 5.0)


def _probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=channels,sample_rate:format=duration",
                          "-of", "json", path], capture_output=True, text=True).stdout
    d = json.loads(out)
    return d["streams"][0]["channels"], int(d["streams"][0]["sample_rate"]), float(d["format"]["duration"])


def _rms(path, af):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", af + ",astats=metadata=0", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return float([ln for ln in err.splitlines() if "RMS level dB" in ln][-1].split()[-1])


def _lufs(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return float([ln for ln in err.splitlines() if ln.strip().startswith("I:")][-1].split()[1])


@pytest.fixture
def take(tmp_path):
    """1.5 s dead air, 2 s quiet 'voice', 1 s dead air, with 50 Hz mains hum all the way through."""
    path = str(tmp_path / "take.m4a")
    subprocess.run(["ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "sine=f=330:d=2,volume=0.06,tremolo=f=5:d=0.6,adelay=1500,apad=whole_dur=4.5",
                    "-f", "lavfi", "-i", "sine=f=50:d=4.5,volume=0.01",
                    "-filter_complex", "amix=inputs=2:normalize=0,pan=stereo|c0=c0|c1=c0", path], check=True)
    return path


def test_clean_voice_trims_evens_out_and_removes_hum(take, tmp_path):
    out = A.clean_voice(take, str(tmp_path / "take.clean.wav"))
    channels, rate, dur = _probe(out)
    assert (channels, rate) == (1, 48000)
    assert 2.0 + A.PAD_START < dur < 2.0 + A.PAD_START + A.PAD_END + 0.15     # dead air trimmed
    assert abs(_lufs(out) - A.TARGET_LUFS) < 1.5                              # social-media loudness
    hum_before = _rms(take, "lowpass=f=60,lowpass=f=60") - _rms(take, "highpass=f=200")
    hum_after = _rms(out, "lowpass=f=60,lowpass=f=60") - _rms(out, "highpass=f=200")
    assert hum_after < hum_before - 6                                         # rumble/hum cut


def test_clean_voice_is_reused_until_the_recording_changes(take, tmp_path):
    dst = str(tmp_path / "take.clean.wav")
    A.clean_voice(take, dst)
    first = os.stat(dst).st_mtime_ns
    A.clean_voice(take, dst)
    assert os.stat(dst).st_mtime_ns == first


def test_tighten_starts_just_before_the_first_word_and_ends_just_after_the_last():
    from commercial.words import Word
    words = [Word("Podcasters,", 1.06, 1.88), Word("streamers:", 1.88, 2.7), Word("only.", 26.94, 27.32)]
    assert A.tighten(words, 29.5) == pytest.approx((1.06 - A.LEAD_IN, 27.32 + A.TAIL))


def test_tighten_never_goes_past_the_recording():
    from commercial.words import Word
    assert A.tighten([Word("hi", 0.05, 0.4), Word("there", 0.5, 2.9)], 3.0) == (0.0, 3.0)
