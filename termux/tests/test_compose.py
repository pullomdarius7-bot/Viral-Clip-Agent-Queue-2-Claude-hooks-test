import os

import pytest
from PIL import ImageChops, ImageStat

from commercial.compose import Composer
from commercial.layout import MONITOR_WINDOW, READY_BOX
from commercial.timeline import Event

TERMUX = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 540, 960   # half size keeps the tests quick; all rules are proportional


@pytest.fixture(scope="module")
def comp():
    return Composer(os.path.join(TERMUX, "assets"), W, H)


EVENTS = [Event(0.0, "scene", ("bedroom",)), Event(2.0, "scene", ("monitor",)),
          Event(4.0, "push_until", ()), Event(5.0, "scene", ("closing",))]


def mean(img, box):
    return sum(ImageStat.Stat(img.crop(box)).mean[:3]) / 3


def test_scene_follows_events(comp):
    corner = (0, 0, 40, 40)
    a, b, c = (mean(comp.frame(t, 0.0, EVENTS), corner) for t in (1.0, 3.0, 6.0))
    assert abs(a - b) > 10 and abs(b - c) > 10


def test_fullbody_clear_of_safe_zones(comp):
    for t in (1.0, 6.0):
        x0, y0, x1, y1 = comp.avatar_layer(t, 1.0, EVENTS + [Event(t, "gesture", ("both", "raise", 2.0))]).getbbox()
        assert x1 <= 0.86 * W and y1 <= 0.78 * H and y0 >= 0.10 * H


def test_monitor_avatar_inside_window(comp):
    t = 4.5   # push-in finished
    wx0, wy0, wx1, wy1 = comp.project(MONITOR_WINDOW, t, EVENTS)
    x0, y0, x1, y1 = comp.avatar_layer(t, 0.5, EVENTS).getbbox()
    assert x0 >= wx0 - 1 and y0 >= wy0 - 1 and x1 <= wx1 + 1 and y1 <= wy1 + 1
    assert comp.last_avatar_scale * 90 >= 0.15 * W     # the face is ~90 px wide in the avatar picture


def test_glow_visible(comp):
    ev = EVENTS[:3]
    t = 4.6
    box = [int(v) for v in comp.project(READY_BOX, t, ev)]
    box = [max(0, box[0]), max(0, box[1]), min(W, box[2]), min(H, box[3])]
    off = mean(comp.frame(t, 0.0, ev), box)
    on = mean(comp.frame(t, 0.0, ev + [Event(4.5, "glow", (2.0,))]), box)
    assert on - off >= 15


def test_gesture_moves_arm(comp):
    t = 6.0
    still = comp.avatar_layer(t, 0.0, EVENTS)
    moved = comp.avatar_layer(t, 0.0, EVENTS + [Event(5.5, "gesture", ("both", "raise", 2.0))])
    assert sum(ImageStat.Stat(ImageChops.difference(still, moved)).sum[:3]) > 1e6


def test_ready_box_in_view_after_push(comp):
    x0, y0, x1, y1 = comp.project(READY_BOX, 4.5, EVENTS)
    assert x0 >= 0 and x1 <= W and y0 >= 0 and y1 <= H


def test_bedroom_avatar_leaves_kid_visible(comp):
    # the frustrated kid (head + upper body) sits around x 260-400, y 540-760 of the bedroom picture
    kx0, ky0, kx1, ky1 = comp.project((260, 540, 400, 760), 1.0, EVENTS[:1])
    layer = comp.avatar_layer(1.0, 0.0, EVENTS[:1]).crop((int(kx0), int(ky0), int(kx1), int(ky1)))
    covered = sum(1 for a in layer.getchannel("A").getdata() if a > 0)
    assert covered < 0.35 * layer.width * layer.height


def test_monitor_captions_clear_of_window_and_ready_box(comp):
    from commercial.compose import CAPTION_Y
    t = 4.6
    cy = comp.caption_y(t, EVENTS) * H
    top, bottom = cy - 0.05 * H, cy + 0.05 * H          # caption text is about 0.1H tall
    for box in (MONITOR_WINDOW, READY_BOX):
        y0, y1 = comp.project(box, t, EVENTS)[1::2]
        assert bottom <= y0 or top >= y1
    assert top >= 0.10 * H                                # clear of the top app bar
    assert comp.caption_y(1.0, EVENTS) == CAPTION_Y["bedroom"]
