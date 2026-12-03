import os

from PIL import Image, ImageChops, ImageStat

from commercial.layout import AVATAR_AREA

A = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def img(name):
    return Image.open(os.path.join(A, name)).convert("RGB")


def test_scenes_exist_and_sized():
    assert img("scene1_bedroom.png").size == (572, 1024)
    assert img("scene2_monitor.png").size == (572, 1024)


def test_monitor_window_is_empty():
    # labels and brackets overlap the window by design, so check where the drawn avatar was
    win = img("scene2_monitor.png").crop(AVATAR_AREA).convert("L")
    dark = sum(1 for v in win.getdata() if v < 60)
    assert dark / (win.width * win.height) < 0.02


def _diff(name, original, box):
    a = img(name).crop(box)
    b = img("originals/" + original).crop(box)
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3


def test_posters_replaced():
    assert _diff("scene1_bedroom.png", "scene1_original.png", (232, 178, 411, 440)) > 40
    assert _diff("scene2_monitor.png", "scene2_original.png", (160, 144, 346, 260)) > 40
