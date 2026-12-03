#!/usr/bin/env python3
"""
avatar_render.py - Make a "talking avatar" video from two pictures and a voice recording.

How it works (plain English):
  1. It listens to your voice recording, slice by slice (12 slices per second by default).
  2. When a slice is loud (you're talking), it shows the "talking" picture (mouth open).
     When a slice is quiet, it shows the "idle" picture (mouth closed).
  3. It glues those pictures together with your audio into a vertical 1080x1920 MP4
     (the size TikTok / Reels / Shorts want).

Needs only Python and ffmpeg (both installable in Termux). No extra Python packages.

Example:
  python avatar_render.py --idle avatar_idle.png --talking avatar_talking.png \
      --audio voice.m4a --out my_video.mp4
"""
import argparse
import array
import math
import os
import shutil
import subprocess
import sys
import tempfile


def die(msg):
    print(f"\nERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd):
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        print(result.stderr.decode(errors="replace")[-2000:], file=sys.stderr)
        die("ffmpeg failed on the step above.")
    return result.stdout


def loudness_per_frame(audio, fps, rate=16000):
    """Return one loudness number for each video frame."""
    raw = run(["ffmpeg", "-v", "error", "-i", audio, "-ac", "1", "-ar", str(rate),
               "-f", "s16le", "-"])
    samples = array.array("h")
    samples.frombytes(raw[: len(raw) - len(raw) % 2])
    if sys.byteorder == "big":
        samples.byteswap()
    per = max(1, rate // fps)
    levels = []
    for i in range(0, len(samples), per):
        chunk = samples[i:i + per]
        levels.append(math.sqrt(sum(s * s for s in chunk) / len(chunk)) if chunk else 0.0)
    return levels


def pick_states(levels, sensitivity, hold):
    """Decide talking (True) / quiet (False) for every frame."""
    if not levels:
        die("The voice recording seems empty.")
    loud = sorted(levels)[int(len(levels) * 0.9)]          # a 'typical loud' level
    threshold = loud * sensitivity
    states, open_for = [], 0
    for lvl in levels:
        if lvl >= threshold and lvl > 50:
            open_for = hold                                 # keep mouth open a moment
        states.append(open_for > 0)
        open_for -= 1
    # Flap the mouth during long talking stretches so it doesn't look frozen open.
    run_len = 0
    for i, s in enumerate(states):
        run_len = run_len + 1 if s else 0
        if s and run_len % 4 == 0 and levels[i] < loud * 0.8:
            states[i] = False
    return states


def main():
    p = argparse.ArgumentParser(description="Talking-avatar video maker for Termux.")
    p.add_argument("--idle", required=True, help="picture with mouth closed")
    p.add_argument("--talking", help="picture with mouth open (optional)")
    p.add_argument("--audio", required=True, help="voice recording (mp3, m4a, wav, ogg, opus...)")
    p.add_argument("--out", default="avatar_video.mp4", help="output video file name")
    p.add_argument("--fps", type=int, default=12, help="mouth updates per second (default 12)")
    p.add_argument("--sensitivity", type=float, default=0.35,
                   help="lower = mouth opens more easily (default 0.35)")
    p.add_argument("--size", default="1080x1920", help="video size WIDTHxHEIGHT (default 1080x1920)")
    a = p.parse_args()

    if not shutil.which("ffmpeg"):
        die("ffmpeg is not installed. In Termux run:  pkg install ffmpeg")
    for f in [a.idle, a.audio] + ([a.talking] if a.talking else []):
        if not os.path.isfile(f):
            die(f"Can't find the file: {f}")
    w, h = a.size.lower().split("x")

    work = tempfile.mkdtemp(prefix="avatar_")
    try:
        # Step 1: make both pictures the exact same size, centered on a black background.
        fit = (f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
               f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1")
        idle = os.path.join(work, "idle.png")
        talk = os.path.join(work, "talk.png")
        print("1/3  Preparing pictures...")
        run(["ffmpeg", "-y", "-v", "error", "-i", a.idle, "-vf", fit, "-frames:v", "1", idle])
        run(["ffmpeg", "-y", "-v", "error", "-i", a.talking or a.idle, "-vf", fit,
             "-frames:v", "1", talk])

        # Step 2: listen to the audio and decide open/closed mouth for every frame.
        print("2/3  Listening to the voice recording...")
        states = pick_states(loudness_per_frame(a.audio, a.fps), a.sensitivity, hold=2)
        talking_pct = 100 * sum(states) / len(states)
        print(f"     {len(states) / a.fps:.1f} seconds of audio, mouth open {talking_pct:.0f}% of the time")

        # Write the picture timeline for ffmpeg (group repeated frames together).
        listing = os.path.join(work, "list.txt")
        frame = 1.0 / a.fps
        with open(listing, "w") as fh:
            i = 0
            while i < len(states):
                j = i
                while j < len(states) and states[j] == states[i]:
                    j += 1
                fh.write(f"file '{talk if states[i] else idle}'\nduration {(j - i) * frame:.4f}\n")
                i = j
            fh.write(f"file '{talk if states[-1] else idle}'\n")

        # Step 3: build the final video.
        print("3/3  Rendering video (this can take a minute on a phone)...")
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", listing,
             "-i", a.audio, "-map", "0:v", "-map", "1:a",
             "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "23", "-c:a", "aac", "-b:a", "160k", "-shortest",
             "-movflags", "+faststart", a.out])
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print(f"\nDone! Your video is: {os.path.abspath(a.out)}")


if __name__ == "__main__":
    main()
