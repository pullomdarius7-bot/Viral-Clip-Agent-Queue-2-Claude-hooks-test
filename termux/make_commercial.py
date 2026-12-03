#!/usr/bin/env python3
"""make_commercial.py - turn your voice recording into the Viral Clip Agent commercial.

    python make_commercial.py --voice my_voice.m4a

What happens (plain English):
  1/5  Cleans up your voice: trims dead air, cuts rumble and background noise, EQ, even loudness
       (saved next to your recording as <name>.clean.wav).
  2/5  Finds when you say each word (Groq; saved next to your recording so re-runs work offline).
  3/5  Lines up the scene changes and gestures in plan.txt with your words.
  4/5  Draws every frame: scenes, camera move, talking avatar, captions.
  5/5  Saves commercial.mp4 with your voice.

Options:  --preview 8      only the first 8 seconds (quick check)
          --size 720x1280  smaller and faster
          --out NAME.mp4   choose the file name
          --raw-voice      use the recording exactly as it is (no clean-up)
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

HOLD_END = 0.7      # seconds the last frame stays after you stop talking


def fail(msg):
    print(f"\nPROBLEM: {msg}")
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description="Make the Viral Clip Agent commercial from your voice recording.")
    ap.add_argument("--voice", required=True, help="your voice recording (m4a, mp3, wav...)")
    ap.add_argument("--out", default="commercial.mp4")
    ap.add_argument("--preview", type=float, default=0, help="only render this many seconds")
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--raw-voice", action="store_true", help="skip the voice clean-up")
    a = ap.parse_args()

    if not os.path.isfile(a.voice):
        fail(f"Can't find your recording: {a.voice}\nType  ls  to see the exact file names in this folder.")
    if not shutil.which("ffmpeg"):
        fail("ffmpeg isn't installed. In Termux run:  pkg install ffmpeg")
    try:
        W, H = (int(v) for v in a.size.lower().split("x"))
    except ValueError:
        fail("--size should look like 1080x1920")

    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        fail("Pillow isn't installed. In Termux run:  pkg install python-pillow")
    import avatar_animate as AA
    from commercial.audio import AudioError, clean_voice, tighten
    from commercial.captions import chunk, draw_captions
    from commercial.compose import Composer
    from commercial.timeline import load_plan
    from commercial.words import SetupError, get_words

    script = open(os.path.join(HERE, "script.txt")).read()
    voice = a.voice
    if a.raw_voice:
        print("1/5  Using your recording as it is (--raw-voice).")
    else:
        print("1/5  Cleaning up your voice (trim, noise, EQ, loudness)...")
        stem = os.path.splitext(os.path.basename(a.voice))[0] + ".clean.wav"
        try:
            try:
                voice = clean_voice(a.voice, os.path.join(os.path.dirname(os.path.abspath(a.voice)), stem))
            except PermissionError:           # can't write next to the recording: keep it in the kit folder
                voice = clean_voice(a.voice, os.path.join(HERE, stem))
        except AudioError as e:
            fail(str(e))

    print("2/5  Finding when you say each word...")
    try:
        words = get_words(voice, script, source=a.voice)
    except SetupError as e:
        fail(str(e))

    levels = AA.loudness(voice, a.fps)
    start, end = 0.0, len(levels) / a.fps
    if not a.raw_voice:                      # start right before the first word, end right after the last
        start, end = tighten(words, end)
        words = [w._replace(start=w.start - start, end=w.end - start) for w in words]
        levels = levels[int(round(start * a.fps)):int(round(end * a.fps))]

    print("3/5  Matching scenes and gestures to your words...")
    events, warnings = load_plan(open(os.path.join(HERE, "plan.txt")).read(), words)
    for w in warnings:
        print("     NOTE:", w)

    duration = len(levels) / a.fps + HOLD_END
    if a.preview:
        duration = min(duration, a.preview)
    total = int(round(duration * a.fps))
    chunks = chunk(words)
    font = os.path.join(HERE, "assets", "TikTokSans-ExtraBold.ttf")
    comp = Composer(os.path.join(HERE, "assets"), W, H)

    print(f"4/5  Drawing {total} frames ({duration:.1f} seconds of video)...")
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-",
         "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", voice, "-map", "0:v", "-map", "1:a", "-af", "apad", "-t", f"{duration:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", a.out],
        stdin=subprocess.PIPE)
    try:
        for i in range(total):
            t = i / a.fps
            level = levels[i] if i < len(levels) else 0.0
            frame = comp.frame(t, level, events)
            draw_captions(frame, chunks, t, font, comp.caption_y(t, events))
            enc.stdin.write(frame.tobytes())
            if i % (a.fps * 2) == 0:
                print(f"     {100 * i / total:5.1f}%  ({t:.0f}s)", flush=True)
        enc.stdin.close()
    except BrokenPipeError:
        pass
    if enc.wait() != 0:
        fail("ffmpeg couldn't save the video (see the message above).")
    print(f"5/5  Done! Your video is: {os.path.abspath(a.out)}")


if __name__ == "__main__":
    main()
