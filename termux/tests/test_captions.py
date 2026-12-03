import os

from PIL import Image, ImageChops

from commercial.captions import chunk, draw_captions
from commercial.words import Word

TERMUX = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(TERMUX, "assets", "TikTokSans-ExtraBold.ttf")
W, H = 1080, 1920


def timed(text, gap_after=None):
    out, t = [], 0.0
    for i, tok in enumerate(text.split()):
        out.append(Word(tok, t, t + 0.35))
        t += 0.4 + (gap_after[1] if gap_after and i == gap_after[0] else 0)
    return out


def blank():
    return Image.new("RGB", (W, H), (0, 0, 0))


def test_chunks_2_to_4_words():
    script = open(os.path.join(TERMUX, "script.txt")).read()
    for c in chunk(timed(script)):
        assert 1 <= len(c) <= 4
        if len(c) == 1:
            assert c[0].text[-1] in '.?:!"'
        for w in c[:-1]:
            assert w.text[-1] not in ".?:!"


def test_no_caption_in_silence():
    words = timed("one two three four. five six", gap_after=(3, 2.0))
    f = blank()
    draw_captions(f, chunk(words), words[3].end + 1.0, FONT)
    assert ImageChops.difference(f, blank()).getbbox() is None


def test_caption_inside_safe_band():
    words = timed("Podcasters, streamers: hours of content")
    f = blank()
    draw_captions(f, chunk(words), 0.1, FONT)
    x0, y0, x1, y1 = ImageChops.difference(f, blank()).getbbox()
    assert x0 >= 54 and x1 <= 928 and y0 >= 0.50 * H and y1 <= 0.72 * H


def _yellow(img):
    return sum(1 for p in img.getdata() if p[0] > 230 and 190 < p[1] < 235 and p[2] < 60)


def test_always_yellow_words():
    words = timed("clip it for free. Three clips.")
    cs = chunk(words)
    c = next(c for c in cs if any(w.text.startswith("free") for w in c))
    other = next(w for w in c if not w.text.startswith("free"))
    with_free = blank()
    draw_captions(with_free, cs, other.start + 0.05, FONT)
    words2 = timed("clip it for good. Three clips.")
    plain = blank()
    draw_captions(plain, chunk(words2), other.start + 0.05, FONT)
    assert _yellow(with_free) > _yellow(plain) + 200


def test_caption_height_can_move_down():
    words = timed("Podcasters, streamers: hours of content")
    f = blank()
    draw_captions(f, chunk(words), 0.1, FONT, center_y=0.735)
    x0, y0, x1, y1 = ImageChops.difference(f, blank()).getbbox()
    assert y0 >= 0.68 * H and y1 <= 0.78 * H
