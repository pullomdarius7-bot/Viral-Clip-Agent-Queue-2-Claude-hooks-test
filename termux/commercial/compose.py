"""Draw one video frame: background scene + camera move + rigged avatar (+ glow).

Plain English:
  * bedroom  - the frustrated-kid room drifts slowly; the full-body avatar stands right of centre.
  * monitor  - the camera pushes in on the Viral Clip Agent screen; the avatar talks from INSIDE the
               preview window (chest-up, tinted, with faint scan lines), under the window's brackets/labels.
  * closing  - the monitor scene, soft-blurred and darker, with the full-body avatar in front.
Captions are added afterwards by captions.py.
"""
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar_animate as AA  # noqa: E402  (the elbow/mouth rig)

from .layout import MONITOR_WINDOW, READY_BOX, SCENE_SIZE  # noqa: E402

UP = 2                                   # scenes are pre-enlarged 2x for sharper camera moves
FULLBODY_H = 0.50                        # body height as a share of the frame
FEET_Y = 0.775                           # feet sit just above the bottom 22% (app buttons)
FEET_X = {"bedroom": 0.28, "closing": 0.47}
BODY_TOP, FEET = 95, AA.RIG["feet"]      # avatar picture: top of hair, feet point
CHEST_CROP = (160, 80, 605, 400)         # avatar picture area shown inside the monitor (head to chest)
PUSH_CENTER = (377, 420)                 # scene point the camera pushes in toward
PUSH_FILL = 0.85                         # the window ends up this share of the frame width
WINDOW_BG = (150, 170, 194)
DEFAULT_PUSH = 6.0                       # seconds, if plan.txt has no push_until
CAPTION_Y = {"bedroom": 0.62, "monitor": 0.21, "closing": 0.62}   # monitor: above the screen, clear of his face and the ready box


def _scene_at(t, events):
    name, start = "bedroom", 0.0
    for e in events:
        if e.kind == "scene" and e.t <= t:
            name, start = e.args[0], e.t
    return name, start


class Composer:
    def __init__(self, assets_dir, W=1080, H=1920):
        self.W, self.H = W, H
        sw, sh = SCENE_SIZE
        big = (sw * UP, sh * UP)
        self.bedroom = Image.open(os.path.join(assets_dir, "scene1_bedroom.png")).convert("RGB").resize(big, Image.LANCZOS)
        mon = Image.open(os.path.join(assets_dir, "scene2_monitor.png")).convert("RGB")
        self.monitor = mon.resize(big, Image.LANCZOS)
        self.overlay = self._window_overlay(mon).resize(big, Image.LANCZOS)
        closing = mon.filter(ImageFilter.GaussianBlur(6))
        self.closing = ImageEnhance.Brightness(closing).enhance(0.75).resize(big, Image.LANCZOS)
        self.base, self.arms, self.jaw, self.jaw_box = AA.build_rig(AA.cut_out(os.path.join(assets_dir, "avatar.jpg")))
        self.scan = Image.new("RGB", (W, H), (255, 255, 255))
        d = ImageDraw.Draw(self.scan)
        for y in range(0, H, 4):
            d.line([(0, y), (W, y)], fill=(234, 234, 234))
        self.last_avatar_scale = 0.0

    @staticmethod
    def _window_overlay(mon):
        """The brackets and labels that sit on top of the monitor window (drawn over the live avatar)."""
        x0, y0, x1, y1 = MONITOR_WINDOW
        alpha = Image.new("L", mon.size, 0)
        px, src = alpha.load(), mon.load()
        for y in range(y0, y1):
            for x in range(x0, x1):
                r, g, b = src[x, y]
                if abs(r - WINDOW_BG[0]) + abs(g - WINDOW_BG[1]) + abs(b - WINDOW_BG[2]) > 60:
                    px[x, y] = 255
        out = mon.convert("RGBA")
        out.putalpha(alpha)
        return out

    # ---------------------------------------------------------------- camera
    def _view(self, t, events):
        """Visible part of the scene, in scene pixels: (centre x, centre y, width)."""
        sw, sh = SCENE_SIZE
        name, start = _scene_at(t, events)
        full = min(sw, sh * self.W / self.H)
        if name == "bedroom":
            return sw / 2 + 8 * math.sin(t * 0.35), sh / 2 + 6 * math.sin(t * 0.27), full / 1.06
        if name == "closing":
            return sw / 2, sh / 2, full / 1.02
        end = next((e.t for e in events if e.kind == "push_until" and e.t > start), start + DEFAULT_PUSH)
        k = AA.ease((t - start) / max(0.1, end - start))
        target = (MONITOR_WINDOW[2] - MONITOR_WINDOW[0]) / PUSH_FILL
        return (sw / 2 + (PUSH_CENTER[0] - sw / 2) * k, sh / 2 + (PUSH_CENTER[1] - sh / 2) * k,
                full / 1.02 + (target - full / 1.02) * k)

    def _extent(self, t, events):
        sw, sh = SCENE_SIZE
        cx, cy, vw = self._view(t, events)
        vh = vw * self.H / self.W
        cx = min(max(cx, vw / 2), sw - vw / 2)
        cy = min(max(cy, vh / 2), sh - vh / 2)
        return cx - vw / 2, cy - vh / 2, cx + vw / 2, cy + vh / 2

    def project(self, box, t, events):
        """Scene-pixel box -> output-pixel box under the current camera."""
        x0, y0, x1, y1 = self._extent(t, events)
        sx, sy = self.W / (x1 - x0), self.H / (y1 - y0)
        return ((box[0] - x0) * sx, (box[1] - y0) * sy, (box[2] - x0) * sx, (box[3] - y0) * sy)

    def _render(self, img, t, events):
        x0, y0, x1, y1 = self._extent(t, events)
        return img.transform((self.W, self.H), Image.EXTENT,
                             (x0 * UP, y0 * UP, x1 * UP, y1 * UP), Image.BILINEAR)

    # ---------------------------------------------------------------- avatar
    def _angles(self, t, level, events):
        cues = []
        for e in events:
            if e.kind == "gesture":
                arm, pose, hold = e.args
                for a in (["left", "right"] if arm == "both" else [arm]):
                    cues.append((e.t, a, AA.POSES[pose], hold))
        angles = {}
        for i, side in enumerate(("left", "right")):
            idle = (4 + 14 * level) * (0.5 + 0.5 * math.sin(t * (2.2 + 0.6 * i) + 1.7 * i))
            g = AA.gesture_angle(t, side, cues)
            angles[side] = g if abs(g) > idle else idle
        return angles

    def _posed_avatar(self, t, level, events):
        av = AA.draw_frame(self.base, self.arms, self.jaw, self.jaw_box, level, self._angles(t, level, events))
        sway = 1.3 * math.sin(t * 1.1) + 1.2 * level * math.sin(t * 7.0)
        return av.rotate(sway, resample=Image.BICUBIC, center=AA.p(FEET))

    def avatar_layer(self, t, level, events):
        layer = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        name, _ = _scene_at(t, events)
        av = self._posed_avatar(t, level, events)
        if name in FEET_X:
            scale = FULLBODY_H * self.H / (FEET[1] - BODY_TOP)
            breathe = 1 + 0.006 * math.sin(t * 2.4)
            img = av.resize((int(av.width * scale), int(av.height * scale * breathe)), Image.BILINEAR)
            fx, fy = AA.p(FEET)
            x = int(FEET_X[name] * self.W - fx * scale)
            y = int(FEET_Y * self.H - fy * scale * breathe - 10 * level * self.H / 1920)
            layer.paste(img, (x, y), img)
        else:
            wx0, wy0, wx1, wy1 = self.project(MONITOR_WINDOW, t, events)
            c = CHEST_CROP
            crop = av.crop(tuple(v + AA.PAD for v in c))
            scale = (wy1 - wy0) / (c[3] - c[1])
            w, h = max(1, int(crop.width * scale)), max(1, int(crop.height * scale))
            img = crop.resize((w, h), Image.BILINEAR)
            rgb = Image.blend(img.convert("RGB"), Image.new("RGB", img.size, WINDOW_BG), 0.2)
            x, y = int((wx0 + wx1 - w) / 2), int(wy0)
            rgb = ImageChops.multiply(rgb, self.scan.crop((x, y, x + w, y + h)))
            img = Image.merge("RGBA", (*rgb.split(), img.getchannel("A")))
            layer.paste(img, (x, y), img)
            clip = Image.new("L", layer.size, 0)
            ImageDraw.Draw(clip).rectangle([wx0, wy0, wx1 - 1, wy1 - 1], fill=255)
            layer.putalpha(ImageChops.multiply(layer.getchannel("A"), clip))
        self.last_avatar_scale = scale
        return layer

    def caption_y(self, t, events):
        return CAPTION_Y[_scene_at(t, events)[0]]

    # ---------------------------------------------------------------- frame
    def frame(self, t, level, events):
        name, _ = _scene_at(t, events)
        bg = self._render({"bedroom": self.bedroom, "monitor": self.monitor, "closing": self.closing}[name], t, events)
        if name == "monitor":
            for e in events:
                if e.kind == "glow" and e.t <= t < e.t + e.args[0]:
                    pulse = 0.5 + 0.5 * math.sin((t - e.t) * 2 * math.pi * 2)
                    box = [int(v) for v in self.project(READY_BOX, t, events)]
                    box = [max(0, box[0]), max(0, box[1]), min(self.W, box[2]), min(self.H, box[3])]
                    if box[2] > box[0] and box[3] > box[1]:
                        region = bg.crop(box)
                        bg.paste(ImageEnhance.Brightness(region).enhance(1.35 + 0.35 * pulse), box[:2])
        out = bg.convert("RGBA")
        out.alpha_composite(self.avatar_layer(t, level, events))
        if name == "monitor":
            out.alpha_composite(self._render(self.overlay, t, events))
        return out.convert("RGB")
