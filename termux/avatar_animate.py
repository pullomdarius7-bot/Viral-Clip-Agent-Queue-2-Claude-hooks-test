#!/usr/bin/env python3
"""
avatar_animate.py - Animate a cartoon avatar over background scenes, driven by your voice.

What it does (plain English):
  * Cuts the avatar out of its black background.
  * MOUTH: the jaw drops open as you talk - louder voice = wider mouth.
  * BODY: the avatar breathes, sways a little, and bounces on loud words.
  * ARMS: forearms bend at the elbow. They make small "talking hands" moves
    on their own, and big gestures (raise / point out / present) at the
    times you list in a cues file.
  * BACKGROUND: shows your scene pictures one after another with a slow camera
    drift and a soft cross-fade between them.
  * Writes a vertical 1080x1920 MP4 with your audio.

Needs: Python, Pillow, ffmpeg. In Termux:  pkg install python python-pillow ffmpeg

Example:
  python avatar_animate.py --avatar avatar.jpg --audio voice.mp4 \
      --scene scene1.png@0 --scene scene2.png@6.2 --cues cues.txt --out final.mp4

The RIG numbers below are measured for the grey-tracksuit avatar (765x1024 picture).
A different avatar picture needs new numbers.
"""
import argparse
import array
import math
import os
import shutil
import subprocess
import sys

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
except ImportError:
    sys.exit("Pillow is missing. In Termux run:  pkg install python-pillow")

# ---------------------------------------------------------------------------
# RIG: where the moving parts are on the ORIGINAL avatar picture (in pixels).
# ---------------------------------------------------------------------------
RIG = {
    "size": (765, 1024),
    "feet": (382, 935),                      # body sways around this point
    "mouth": {"center": (380, 279), "width": 30,
              "jaw_box": (352, 281, 408, 316), "max_open": 12},
    "arms": {
        # 'out' = which rotation direction swings the hand away from the body
        "left":  {"pivot": (270, 515), "radius": 27, "out": -1,
                  "poly": [(212, 515), (301, 515), (302, 590), (299, 602),
                           (301, 645), (291, 668), (270, 681), (232, 681), (212, 660)]},
        "right": {"pivot": (492, 515), "radius": 27, "out": +1,
                  "poly": [(461, 515), (554, 515), (554, 660), (536, 681),
                           (490, 681), (470, 668), (455, 642), (458, 602), (456, 590)]},
    },
}
PAD = 220          # empty border added around the avatar so arms/sway never get clipped

# Gesture poses: forearm angle in degrees away from hanging straight down.
#   positive = hand swings outward, negative = hand swings across the body
POSES = {
    "rest": 0, "out": 60, "raise": 105, "point": 85, "across": -35,
}


def die(msg):
    sys.exit(f"\nERROR: {msg}")


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        print(r.stderr.decode(errors="replace")[-2000:], file=sys.stderr)
        die("ffmpeg failed on the step above.")
    return r.stdout


# ---------------------------------------------------------------- audio ----
def loudness(audio, fps, rate=16000):
    raw = run(["ffmpeg", "-v", "error", "-i", audio, "-vn", "-ac", "1", "-ar", str(rate),
               "-f", "s16le", "-"])
    s = array.array("h")
    s.frombytes(raw[: len(raw) - len(raw) % 2])
    if sys.byteorder == "big":
        s.byteswap()
    per = rate / fps
    out, i = [], 0.0
    while int(i) < len(s):
        chunk = s[int(i):int(i + per)]
        out.append(math.sqrt(sum(v * v for v in chunk) / len(chunk)) if chunk else 0.0)
        i += per
    if not out:
        die("The audio seems empty.")
    loud = sorted(out)[int(len(out) * 0.92)] or 1.0
    # 0..1, then smooth so the mouth opens fast and closes a bit slower
    norm, sm = [], 0.0
    for v in out:
        x = min(1.0, v / loud)
        x = 0.0 if x < 0.12 else (x - 0.12) / 0.88
        sm = x if x > sm else sm * 0.55 + x * 0.45
        norm.append(sm)
    return norm


# ---------------------------------------------------------------- cues -----
def load_cues(path):
    """Each line:  START_SECONDS  ARM(left/right/both)  POSE  [HOLD_SECONDS]"""
    cues = []
    if not path:
        return cues
    with open(path) as fh:
        for n, line in enumerate(fh, 1):
            line = line.split("#")[0].strip()
            if not line:
                continue
            parts = line.split()
            try:
                t, arm, pose = float(parts[0]), parts[1].lower(), parts[2].lower()
                hold = float(parts[3]) if len(parts) > 3 else 1.0
            except (IndexError, ValueError):
                die(f"cues file line {n} doesn't look right: {line}")
            if pose not in POSES:
                die(f"cues line {n}: unknown pose '{pose}'. Use one of: {', '.join(POSES)}")
            arms = ["left", "right"] if arm == "both" else [arm]
            for a in arms:
                if a not in ("left", "right"):
                    die(f"cues line {n}: arm must be left, right or both")
                cues.append((t, a, POSES[pose], hold))
    return cues


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def gesture_angle(t, arm, cues, ramp=0.3):
    best = 0.0
    for start, a, ang, hold in cues:
        if a != arm or t < start - ramp or t > start + hold + ramp:
            continue
        w = ease((t - start + ramp) / ramp) if t < start else ease((start + hold + ramp - t) / ramp)
        if abs(ang * w) > abs(best):
            best = ang * w
    return best


# ---------------------------------------------------------------- avatar ---
def cut_out(path):
    img = Image.open(path).convert("RGB")
    if img.size != RIG["size"]:
        img = img.resize(RIG["size"], Image.LANCZOS)
    w, h = img.size
    marked = img.copy()
    KEY = (255, 0, 255)
    for corner in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        ImageDraw.floodfill(marked, corner, KEY, thresh=70)
    r, g, b = marked.split()
    is_key = ImageChops.multiply(
        ImageChops.multiply(r.point(lambda v: 255 if v == 255 else 0),
                            g.point(lambda v: 255 if v == 0 else 0)),
        b.point(lambda v: 255 if v == 255 else 0))
    alpha = ImageChops.invert(is_key).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    rgba = img.convert("RGBA")
    rgba.putalpha(alpha)
    canvas = Image.new("RGBA", (w + 2 * PAD, h + 2 * PAD), (0, 0, 0, 0))
    canvas.paste(rgba, (PAD, PAD))
    return canvas


def p(pt):
    return (pt[0] + PAD, pt[1] + PAD)


def build_rig(avatar):
    base = avatar.copy()
    arms = {}
    for name, arm in RIG["arms"].items():
        poly = [p(q) for q in arm["poly"]]
        px, py = p(arm["pivot"])
        r = arm["radius"]
        mask = Image.new("L", avatar.size, 0)
        d = ImageDraw.Draw(mask)
        d.polygon(poly, fill=255)
        d.ellipse([px - r, py - r, px + r, py + r], fill=255)
        piece = Image.new("RGBA", avatar.size, (0, 0, 0, 0))
        piece.paste(avatar, (0, 0), mask)
        # crop a square around the elbow so rotating is cheap
        R = 210
        box = (px - R, py - R, px + R, py + R)
        arms[name] = {"piece": piece.crop(box), "box": box, "out": arm["out"]}
        # remove the forearm from the base picture (it gets pasted back rotated)
        hole = Image.new("L", avatar.size, 0)
        ImageDraw.Draw(hole).polygon(poly, fill=255)
        a = base.getchannel("A")
        a.paste(0, (0, 0), hole)
        base.putalpha(a)
    m = RIG["mouth"]
    jb = m["jaw_box"]
    jaw_box = (jb[0] + PAD, jb[1] + PAD, jb[2] + PAD, jb[3] + PAD)
    jaw = avatar.crop(jaw_box)
    jm = Image.new("L", jaw.size, 0)
    ImageDraw.Draw(jm).ellipse([5, 3, jaw.size[0] - 6, jaw.size[1] - 4], fill=255)
    jaw.putalpha(ImageChops.multiply(jaw.getchannel("A"), jm.filter(ImageFilter.GaussianBlur(3.5))))
    return base, arms, jaw, jaw_box


def draw_frame(base, arms, jaw, jaw_box, mouth_open, arm_angles):
    f = base.copy()
    # MOUTH: drop the chin a little, then draw a rounded open mouth over the lips.
    o = mouth_open * RIG["mouth"]["max_open"]
    if o >= 1:
        f.alpha_composite(jaw, (jaw_box[0], jaw_box[1] + int(o * 0.45)))
        cx, cy = p(RIG["mouth"]["center"])
        hw = RIG["mouth"]["width"] / 2 - 4 + o * 0.35
        top, bot = cy - 1 - o * 0.25, cy + 1 + o * 0.9
        d = ImageDraw.Draw(f)
        d.ellipse([cx - hw - 2, top - 2, cx + hw + 2, bot + 2], fill=(118, 62, 52, 255))   # lips
        d.ellipse([cx - hw, top, cx + hw, bot], fill=(40, 12, 14, 255))                  # inside
        if o >= 4:
            d.chord([cx - hw + 3, top, cx + hw - 3, top + (bot - top) * 0.7], 200, 340,
                    fill=(238, 236, 228, 255))                                           # teeth
        if o >= 7:
            d.chord([cx - hw * 0.6, bot - (bot - top) * 0.45, cx + hw * 0.6, bot + 2], 200, 340,
                    fill=(150, 60, 62, 255))                                             # tongue
    # ARMS: rotate each forearm around its elbow.
    for name, arm in arms.items():
        ang = arm_angles.get(name, 0.0) * arm["out"]
        piece = arm["piece"] if abs(ang) < 0.3 else arm["piece"].rotate(ang, resample=Image.BICUBIC)
        f.alpha_composite(piece, arm["box"][:2])
    return f


# ---------------------------------------------------------------- scenes ---
def load_scenes(specs, W, H, zoom=1.1):
    scenes = []
    for spec in specs:
        path, _, start = spec.rpartition("@")
        if not path:
            path, start = spec, "0"
        if not os.path.isfile(path):
            die(f"Can't find scene picture: {path}")
        im = Image.open(path).convert("RGB")
        s = max(W / im.width, H / im.height) * zoom
        scenes.append((float(start), im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)))
    scenes.sort(key=lambda x: x[0])
    return scenes


def scene_at(scenes, t, W, H, fade=0.4):
    def view(i):
        start, im = scenes[i]
        end = scenes[i + 1][0] if i + 1 < len(scenes) else start + 30
        k = min(1.0, (t - start) / max(1.0, end - start))
        dx, dy = im.width - W, im.height - H
        x = int(dx * (0.5 + 0.5 * (k - 0.5) * (1 if i % 2 else -1)))
        y = int(dy * (0.3 + 0.4 * k))
        return im.crop((x, y, x + W, y + H))
    idx = 0
    for i, (start, _) in enumerate(scenes):
        if t >= start:
            idx = i
    bg = view(idx)
    if idx > 0 and t < scenes[idx][0] + fade:
        bg = Image.blend(view(idx - 1), bg, (t - scenes[idx][0]) / fade)
    return bg


# ---------------------------------------------------------------- main -----
def main():
    ap = argparse.ArgumentParser(description="Voice-driven avatar animator for Termux.")
    ap.add_argument("--avatar", required=True)
    ap.add_argument("--audio", required=True, help="voice recording (mp3/m4a/wav/mp4...)")
    ap.add_argument("--scene", action="append", default=[],
                    help="background picture and start time, e.g. scene1.png@0 (repeatable)")
    ap.add_argument("--cues", help="gesture cues text file (optional)")
    ap.add_argument("--out", default="avatar_video.mp4")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--avatar-height", type=float, default=0.55,
                    help="avatar height as a share of the video height (default 0.55)")
    ap.add_argument("--position", default="right", choices=["left", "center", "right"])
    ap.add_argument("--preview", type=float, default=0,
                    help="only render this many seconds (quick test)")
    a = ap.parse_args()

    if not shutil.which("ffmpeg"):
        die("ffmpeg is not installed. In Termux run:  pkg install ffmpeg")
    for f in (a.avatar, a.audio):
        if not os.path.isfile(f):
            die(f"Can't find the file: {f}")
    W, H = (int(v) for v in a.size.lower().split("x"))

    print("1/4  Cutting out and rigging the avatar...")
    base, arms, jaw, jaw_box = build_rig(cut_out(a.avatar))
    # scale avatar so the body (not the empty padding) is the requested height
    body_h = (RIG["feet"][1] - 95)
    scale = a.avatar_height * H / body_h
    out_w, out_h = int(base.width * scale), int(base.height * scale)
    feet = p(RIG["feet"])

    print("2/4  Listening to the voice...")
    levels = loudness(a.audio, a.fps)
    cues = load_cues(a.cues)
    scenes = load_scenes(a.scene, W, H) if a.scene else None
    total = len(levels) if not a.preview else min(len(levels), int(a.preview * a.fps))

    feet_x = {"left": 0.27, "center": 0.5, "right": 0.71}[a.position] * W
    feet_y = H - 0.03 * H

    print(f"3/4  Drawing {total} frames (about {total / a.fps:.0f} seconds of video)...")
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-",
         "-i", a.audio, "-map", "0:v", "-map", "1:a",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", a.out],
        stdin=subprocess.PIPE)

    talk_phase = {"left": 0.0, "right": 1.7}
    for i in range(total):
        t = i / a.fps
        lv = levels[i]
        # idle "talking hands": small swings that grow while you speak
        angles = {}
        for side in ("left", "right"):
            talk_phase[side] += (0.9 + 2.2 * lv) / a.fps * 2 * math.pi * 0.35
            small = 4 + 14 * lv
            idle = small * (0.5 + 0.5 * math.sin(talk_phase[side]))
            g = gesture_angle(t, side, cues)
            angles[side] = g if abs(g) > idle else idle
        frame = draw_frame(base, arms, jaw, jaw_box, lv, angles)

        # whole-body motion: slow sway + breathing + bounce on loud words
        sway = 1.3 * math.sin(t * 1.1) + 1.2 * lv * math.sin(t * 7.0)
        bounce = 10 * lv
        breathe = 1 + 0.006 * math.sin(t * 2.4)
        frame = frame.rotate(sway, resample=Image.BICUBIC, center=feet)
        fw, fh = int(out_w), int(out_h * breathe)
        frame = frame.resize((fw, fh), Image.BILINEAR)

        bg = scene_at(scenes, t, W, H) if scenes else Image.new("RGB", (W, H), (12, 12, 16))
        bg = bg.convert("RGBA")
        x = int(feet_x - feet[0] * scale)
        y = int(feet_y - feet[1] * scale * breathe - bounce)
        bg.alpha_composite(frame, (x, y)) if x >= 0 and y >= 0 else bg.paste(frame, (x, y), frame)
        enc.stdin.write(bg.convert("RGB").tobytes())
        if i % (a.fps * 2) == 0:
            print(f"     {100 * i / total:5.1f}%  ({t:.0f}s)", flush=True)

    enc.stdin.close()
    if enc.wait() != 0:
        die("ffmpeg failed while saving the video.")
    print(f"4/4  Done! Your video is: {os.path.abspath(a.out)}")


if __name__ == "__main__":
    main()
