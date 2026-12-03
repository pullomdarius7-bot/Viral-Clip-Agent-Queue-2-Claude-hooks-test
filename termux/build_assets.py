#!/usr/bin/env python3
"""build_assets.py - make the fixed scene pictures for the commercial (run once, in the cloud; needs numpy).

Plain English: takes the original AI pictures and
  * swaps the rapper look-alike posters for D.P.'s crown logo + @viralclipppps31,
  * redraws the tape on the poster corners,
  * fixes the garbled monitor text ("Autonized", "10% iseating", "106 tests" ...),
  * erases the drawn avatar inside the monitor window so the live, talking one can go there.
Output: assets/scene1_bedroom.png, assets/scene2_monitor.png, assets/avatar.jpg
"""
import math
import os
import shutil

import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FONT = os.path.join(HERE, "assets", "TikTokSans-ExtraBold.ttf")
FONTB = os.path.join(HERE, "assets", "TikTokSans-Bold.ttf")
HANDLE = "@viralclipppps31"
from commercial.layout import AVATAR_AREA  # noqa: E402  (where the drawn avatar sat)
logo = None

def fit_font(text, path, width, start=200):
    s = start
    while s > 6:
        f = ImageFont.truetype(path, s)
        if f.getbbox(text)[2] - f.getbbox(text)[0] <= width: return f
        s -= 2
    return ImageFont.truetype(path, 6)

def handle_text(d, cx, y, width, colour=(255, 214, 0)):
    f = fit_font(HANDLE, FONT, width)
    b = f.getbbox(HANDLE); w = b[2] - b[0]
    d.text((cx - w / 2 - b[0], y), HANDLE, font=f, fill=colour, stroke_width=max(2, f.size // 14), stroke_fill=(0, 0, 0))
    return b[3] - b[1]

def poster_tall():
    c = Image.new("RGB", (600, 1050), (0, 0, 0)); c.paste(logo.resize((600, 600), Image.LANCZOS), (0, 70))
    d = ImageDraw.Draw(c)
    for i, col in enumerate([(220, 30, 30), (255, 214, 0), (20, 170, 60)]):
        d.rectangle([0, 1000 + i * 17, 600, 1016 + i * 17], fill=col)
    handle_text(d, 300, 735, 540); return c

def poster_wide():
    c = Image.new("RGB", (600, 450), (0, 0, 0)); c.paste(logo.resize((380, 380), Image.LANCZOS), (110, 70))
    d = ImageDraw.Draw(c); handle_text(d, 300, 14, 440); return c

def coeffs(dst, w, h):
    src = [(0, 0), (w, 0), (w, h), (0, h)]; A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]; B += [u, v]
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()

def warp_in(scene, art, quad):
    w = art.transform(scene.size, Image.PERSPECTIVE, coeffs(quad, *art.size), Image.BICUBIC)
    m = Image.new("L", scene.size, 0); ImageDraw.Draw(m).polygon(quad, fill=255)
    out = scene.copy(); out.paste(w, (0, 0), m.filter(ImageFilter.GaussianBlur(0.6))); return out

def restore(out, orig, polys=(), ellipses=()):
    m = Image.new("L", out.size, 0); d = ImageDraw.Draw(m)
    for p in polys: d.polygon(p, fill=255)
    for e in ellipses: d.ellipse(e, fill=255)
    out.paste(orig, (0, 0), m); return out

def tape(img, cx, cy, ang, L=24, W=8):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    c, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    pts = [(cx + dx * c - dy * sn, cy + dx * sn + dy * c) for dx, dy in [(-L/2, -W/2), (L/2, -W/2), (L/2, W/2), (-L/2, W/2)]]
    d.polygon(pts, fill=(222, 224, 230, 225), outline=(60, 60, 70, 255))
    base = img.convert("RGBA"); base.alpha_composite(lay); return base.convert("RGB")

def label(d, box, text, path, colour, bg, align="center"):
    d.rectangle(box, fill=bg)
    f = fit_font(text, path, box[2] - box[0] - 4, start=box[3] - box[1])
    b = f.getbbox(text); w, h = b[2] - b[0], b[3] - b[1]
    x = box[0] + 2 if align == "left" else (box[0] + box[2] - w) / 2
    d.text((x - b[0], (box[1] + box[3] - h) / 2 - b[1]), text, font=f, fill=colour)



def paint_out_avatar(scene, original):
    """Erase the drawn avatar from the monitor's preview window; keep the brackets and labels."""
    x0, y0, x1, y1 = AVATAR_AREA
    top, bot = original.getpixel((225, 330)), original.getpixel((225, 490))
    out = scene.copy()
    px = out.load()
    for y in range(y0, y1):
        k = (y - y0) / (y1 - y0)
        bg = tuple(int(a + (b - a) * k) for a, b in zip(top, bot))
        for x in range(x0, x1):
            r, g, b = original.getpixel((x, y))
            bracket = (g > 150 and g > r + 60) or (r > 150 and r > g + 60)
            if not bracket:
                px[x, y] = bg
    return out


def main(originals_dir, out_dir):
    global logo
    logo = Image.open(os.path.join(originals_dir, "logo.png")).convert("RGB")
    o1 = Image.open(os.path.join(originals_dir, "scene1_original.png")).convert("RGB")
    s1 = warp_in(o1, poster_tall(), [(232, 178), (410, 123), (411, 440), (232, 438)])
    for cx, cy, a in [(234, 180, -60), (407, 127, 40), (234, 436, 45), (408, 437, -45)]:
        s1 = tape(s1, cx, cy, a, L=26, W=9)
    s1.save(os.path.join(out_dir, "scene1_bedroom.png"))

    o2 = Image.open(os.path.join(originals_dir, "scene2_original.png")).convert("RGB")
    s2 = warp_in(o2, poster_wide(), [(160, 144), (346, 155), (347, 295), (160, 295)])
    bezel = [(0, 266 - 160 * 0.031), (572, 266 + 412 * 0.031), (572, 1024), (0, 1024)]
    s2 = restore(s2, o2, polys=[bezel], ellipses=[(330, 261, 366, 297)])
    for cx, cy, a in [(163, 148, -55), (343, 160, 50)]:
        s2 = tape(s2, cx, cy, a, L=22, W=7)
    s2 = paint_out_avatar(s2, o2)
    d = ImageDraw.Draw(s2)
    bar = o2.getpixel((200, 287)); panel = o2.getpixel((130, 455)); dark = (27, 37, 52)
    label(d, (44, 280, 152, 294), "Viral Clip Agent", FONTB, (25, 28, 36), bar, align="left")
    label(d, (128, 421, 262, 437), "Clipping your stream...", FONTB, (235, 240, 245), panel)
    d.rectangle([123, 439, 270, 447], fill=(40, 48, 62)); d.rectangle([123, 439, 123 + int(147 * 0.64), 447], fill=(80, 200, 235))
    label(d, (160, 448, 232, 463), "64%", FONTB, (235, 240, 245), panel)
    label(d, (461, 393, 560, 409), "Finding the best moments", FONTB, (235, 240, 245), dark)
    label(d, (447, 559, 518, 570), "3 clips ready", FONTB, (235, 240, 245), dark)
    s2.save(os.path.join(out_dir, "scene2_monitor.png"))
    shutil.copy(os.path.join(originals_dir, "avatar.jpg"), os.path.join(out_dir, "avatar.jpg"))


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    main(os.path.join(here, "assets", "originals"), os.path.join(here, "assets"))
    print("Scene pictures written to", os.path.join(here, "assets"))
