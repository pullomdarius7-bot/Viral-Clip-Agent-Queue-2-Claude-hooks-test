"""The avatar rig: clean outline, natural mouth, natural elbows."""
import os

import pytest
from PIL import ImageChops, ImageFilter

import avatar_animate as AA

TERMUX = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = AA.PAD


@pytest.fixture(scope="module")
def rig():
    return AA.build_rig(AA.cut_out(os.path.join(TERMUX, "assets", "avatar.jpg")))


def test_cutout_drops_the_baked_sticker_outline():
    av = AA.cut_out(os.path.join(TERMUX, "assets", "avatar.jpg"))
    assert av.getpixel((236 + P, 600 + P))[3] == 0          # white outline left of the left forearm
    assert av.getpixel((298 + P, 560 + P))[3] == 0          # white fill between arm and body
    assert av.getpixel((276 + P, 905 + P))[3] > 200         # the white sneaker stays


def _edge_band_white_share(img):
    a = img.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    inner = a.filter(ImageFilter.MinFilter(5))
    band = ImageChops.subtract(a, inner)
    px, bx = img.load(), band.load()
    total = white = 0
    for y in range(img.height):
        for x in range(img.width):
            if bx[x, y]:
                total += 1
                r, g, b, _ = px[x, y]
                white += min(r, g, b) > 225
    return white / total


@pytest.mark.parametrize("angles", [{}, {"left": 90, "right": 90}, {"left": 60, "right": -25}])
def test_outline_never_breaks(rig, angles):
    frame = AA.draw_frame(*rig, 0.0, angles)
    assert _edge_band_white_share(frame) > 0.97


def test_mouth_opens_between_the_lips_and_centred(rig):
    closed = AA.draw_frame(*rig, 0.0, {})
    open_ = AA.draw_frame(*rig, 1.0, {})
    x0, y0, x1, y1 = ImageChops.difference(closed.convert("RGB"), open_.convert("RGB")).getbbox()
    cx = AA.RIG["mouth"]["center"][0] + P
    assert abs((x0 + x1) / 2 - cx) <= 3
    assert y0 >= AA.RIG["mouth"]["lip_line"] + P - 2          # the upper lip is untouched
    r, g, b, _ = open_.getpixel((cx, AA.RIG["mouth"]["lip_line"] + P + 4))
    assert max(r, g, b) < 90                                  # dark mouth opening right below the lip line


def test_poses_stay_in_a_human_range():
    assert max(AA.POSES.values()) <= 95 and min(AA.POSES.values()) >= -30


def test_forearm_shortens_as_it_lifts_toward_camera():
    assert AA.forearm_length(0) == 1.0
    assert AA.forearm_length(90) <= 0.82


def test_forearm_piece_is_one_solid_part(rig):
    """A stray strip of body edge inside the forearm cut-out would swing away with the arm (white slivers)."""
    from PIL import ImageDraw
    _, arms, _, _ = rig
    for name, arm in arms.items():
        m = arm["piece"].getchannel("A").point(lambda v: 255 if v > 40 else 0)
        total = m.histogram()[255]
        R = m.width // 2
        ImageDraw.floodfill(m, (R, R), 128)
        assert m.histogram()[128] > 0.98 * total, name
