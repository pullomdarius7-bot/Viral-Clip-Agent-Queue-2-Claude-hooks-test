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
    # the mouth opens BETWEEN the lips: the lower lip + chin drop (most in the middle, not at the corners)
    "mouth": {"center": (380, 278), "lip_line": 278, "corners": (359, 401),
              "lower_box": (348, 278, 412, 322), "max_open": 10},
    "arms": {
        # 'out' = which rotation direction swings the hand away from the body
        "left":  {"pivot": (270, 500), "radius": 27, "out": -1,
                  "poly": [(212, 500), (301, 500), (302, 590), (299, 602),
                           (301, 645), (291, 668), (270, 681), (232, 681), (212, 660)]},
        "right": {"pivot": (492, 500), "radius": 27, "out": +1,
                  "poly": [(461, 500), (554, 500), (554, 660), (536, 681),
                           (490, 681), (470, 668), (455, 642), (458, 602), (456, 590)]},
    },
}
PAD = 220          # empty border added around the avatar so arms/sway never get clipped
OUTLINE = 11       # white sticker outline, redrawn around the posed body every frame (so it never breaks)

# Gesture poses: forearm angle in degrees away from hanging straight down.
#   positive = hand swings outward, negative = hand swings across the body
POSES = {
    "rest": 0, "out": 30, "raise": 90, "point": 70, "across": -25,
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


def ease_back(x, overshoot=1.2):
    """Ease in with a small overshoot, so a gesture lands with a bit of snap like a real arm."""
    x = max(0.0, min(1.0, x)) - 1
    return 1 + (overshoot + 1) * x ** 3 + overshoot * x ** 2


def forearm_length(angle):
    """A forearm lifting toward the camera looks shorter (foreshortening)."""
    return 1 - 0.22 * math.sin(math.radians(min(abs(angle), 90)))


def gesture_angle(t, arm, cues, ramp=0.3):
    best = 0.0
    for start, a, ang, hold in cues:
        if a != arm or t < start - ramp or t > start + hold + ramp:
            continue
        w = ease_back((t - start + ramp) / ramp) if t < start else ease((start + hold + ramp - t) / ramp)
        if abs(ang * w) > abs(best):
            best = ang * w
    return best


# ---------------------------------------------------------------- avatar ---
def cut_out(path):
    """Cut the avatar out of its black background AND drop the baked-in white sticker outline
    (it gets redrawn around the posed body every frame by add_outline, so it can't break)."""
    img = Image.open(path).convert("RGB")
    if img.size != RIG["size"]:
        img = img.resize(RIG["size"], Image.LANCZOS)
    w, h = img.size
    marked = img.copy()
    KEY = (255, 0, 255)
    for corner in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        ImageDraw.floodfill(marked, corner, KEY, thresh=70)
    src, mk = img.load(), marked.load()
    # outside (black background) or sticker-white -> 255; flood from a corner keeps only the white
    # that touches the outside (the sticker), not the sneakers, chain or eyes inside the drawing
    region = Image.new("L", (w, h), 0)
    rp = region.load()
    for y in range(h):
        for x in range(w):
            if mk[x, y] == KEY or min(src[x, y]) > 175:
                rp[x, y] = 255
    ImageDraw.floodfill(region, (0, 0), 128, thresh=0)
    alpha = region.point(lambda v: 0 if v == 128 else 255)
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.7))
    rgba = img.convert("RGBA")
    rgba.putalpha(alpha)
    canvas = Image.new("RGBA", (w + 2 * PAD, h + 2 * PAD), (0, 0, 0, 0))
    canvas.paste(rgba, (PAD, PAD))
    return canvas


def add_outline(img, width=OUTLINE):
    """White sticker outline around whatever the body looks like right now."""
    box = img.getchannel("A").getbbox()
    if not box:
        return img
    m = width * 2
    box = (max(0, box[0] - m), max(0, box[1] - m), min(img.width, box[2] + m), min(img.height, box[3] + m))
    part = img.crop(box)
    grown = part.getchannel("A").filter(ImageFilter.GaussianBlur(width / 1.75)).point(lambda v: 255 if v > 10 else 0)
    grown = grown.filter(ImageFilter.GaussianBlur(0.8))
    out = Image.new("RGBA", part.size, (255, 255, 255, 0))
    out.putalpha(grown)
    out.alpha_composite(part)
    full = Image.new("RGBA", img.size, (0, 0, 0, 0))
    full.paste(out, box[:2])
    return full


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
        # keep only the part joined to the elbow: a strip of body edge caught inside the polygon
        # would otherwise swing away with the forearm as a loose sliver
        solid = ImageChops.multiply(mask, avatar.getchannel("A").point(lambda v: 255 if v > 40 else 0))
        ImageDraw.floodfill(solid, (px, py), 128)
        keep = solid.point(lambda v: 255 if v == 128 else 0).filter(ImageFilter.MaxFilter(3))
        mask = ImageChops.multiply(mask, keep)
        piece = Image.new("RGBA", avatar.size, (0, 0, 0, 0))
        piece.paste(avatar, (0, 0), mask)
        # crop a square around the elbow so rotating is cheap
        R = 210
        box = (px - R, py - R, px + R, py + R)
        arms[name] = {"piece": piece.crop(box), "box": box, "out": arm["out"]}
        # remove the forearm from the base picture (it gets pasted back rotated)
        hole = Image.new("L", avatar.size, 0)
        ImageDraw.Draw(hole).polygon(poly, fill=255)
        hole = ImageChops.multiply(hole, keep)
        a = base.getchannel("A")
        a.paste(0, (0, 0), hole)
        base.putalpha(a)
    lb = RIG["mouth"]["lower_box"]
    lower_box = (lb[0] + PAD, lb[1] + PAD, lb[2] + PAD, lb[3] + PAD)
    lower = avatar.crop(lower_box)              # lower lip + chin: drops when the mouth opens
    fade = Image.new("L", lower.size, 0)        # soft sides and bottom, hard top (the lip line)
    ImageDraw.Draw(fade).rounded_rectangle([4, -20, lower.width - 5, lower.height - 4], radius=14, fill=255)
    lower.putalpha(ImageChops.multiply(lower.getchannel("A"), fade.filter(ImageFilter.GaussianBlur(3))))
    return base, arms, lower, lower_box


def _drop(x, o):
    """How far the lower lip drops at column x: most in the middle, nothing at the mouth corners."""
    c0, c1 = (v + PAD for v in RIG["mouth"]["corners"])
    if x <= c0 or x >= c1:
        return 0.0
    return o * math.sin(math.pi * (x - c0) / (c1 - c0)) ** 0.8


def draw_mouth(f, lower, lower_box, mouth_open):
    o = mouth_open * RIG["mouth"]["max_open"]
    if o < 0.8:
        return
    lip = RIG["mouth"]["lip_line"] + PAD
    c0, c1 = (v + PAD for v in RIG["mouth"]["corners"])
    cx = RIG["mouth"]["center"][0] + PAD
    d = ImageDraw.Draw(f)
    xs = range(c0, c1 + 1)
    d.polygon([(x, lip) for x in xs] + [(x, lip + _drop(x, o) + 2) for x in reversed(xs)], fill=(42, 12, 15, 255))
    if o >= 3:      # upper teeth
        d.polygon([(x, lip) for x in xs] + [(x, lip + min(3.5, 0.4 * _drop(x, o))) for x in reversed(xs)],
                  fill=(238, 236, 228, 255))
    if o >= 6:      # tongue
        d.ellipse([cx - 9, lip + o * 0.55, cx + 9, lip + o + 3], fill=(150, 58, 60, 255))
    # lower lip + chin, dropped column by column (corners stay put, middle drops most)
    for x in range(0, lower.width, 2):
        X = lower_box[0] + x
        f.alpha_composite(lower.crop((x, 0, x + 2, lower.height)), (X, lower_box[1] + int(round(_drop(X, o)))))


def draw_frame(base, arms, lower, lower_box, mouth_open, arm_angles):
    body = base.copy()
    draw_mouth(body, lower, lower_box, mouth_open)
    f = Image.new("RGBA", base.size, (0, 0, 0, 0))
    # ARMS: each forearm bends at the elbow and is tucked UNDER the upper arm, so the joint stays round.
    for name, arm in arms.items():
        a = arm_angles.get(name, 0.0)
        piece = arm["piece"]
        k = forearm_length(a)
        if k < 0.999:   # foreshorten around the elbow (the centre of the piece)
            R = piece.height // 2
            squashed = piece.resize((piece.width, max(1, int(piece.height * k))), Image.BICUBIC)
            piece = Image.new("RGBA", arm["piece"].size, (0, 0, 0, 0))
            piece.paste(squashed, (0, int(R - R * k)))
        ang = a * arm["out"]
        if abs(ang) >= 0.3:
            piece = piece.rotate(ang, resample=Image.BICUBIC)
        f.alpha_composite(piece, arm["box"][:2])
    f.alpha_composite(body)
    return add_outline(f)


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
