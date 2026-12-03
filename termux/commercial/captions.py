"""Big word-by-word captions.

Plain English: the script is shown 2-4 words at a time in the middle of the screen (clear of the
TikTok / Reels / Shorts buttons). The word being spoken turns yellow; "CLIPS" and "FREE" are always
yellow. Nothing shows during long pauses.
"""
from PIL import ImageDraw, ImageFont

YELLOW = (255, 214, 0)
WHITE = (255, 255, 255)
SENTENCE_END = ".?:!"
SAFE_LEFT, SAFE_RIGHT = 0.05, 0.86      # share of the width captions may use
CENTER_Y = 0.62                          # share of the height
HOLD = 0.25                              # seconds a chunk stays after its last word

_fonts = {}


def _font(path, size):
    if (path, size) not in _fonts:
        _fonts[(path, size)] = ImageFont.truetype(path, size)
    return _fonts[(path, size)]


def chunk(words, max_gap=0.6):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        end_sentence = w.text.rstrip('"\'').endswith(tuple(SENTENCE_END))
        if (len(cur) == 4 or end_sentence or nxt is None or nxt.start - w.end > max_gap
                or (w.text.endswith(",") and len(cur) >= 2)):
            chunks.append(cur)
            cur = []
    # never leave a lonely word mid-sentence: give it to the next chunk
    fixed = []
    for c in chunks:
        if fixed and len(fixed[-1]) == 1 and not fixed[-1][0].text.rstrip('"\'').endswith(tuple(SENTENCE_END)) \
                and len(c) < 4:
            c = fixed.pop() + c
        fixed.append(c)
    return fixed


def _display(word):
    text = word.text.replace('"', "")
    key = text.lower().strip(".,?!:")
    if word.text.startswith('"') and key == "clips":
        return text.upper(), True
    if key == "free":
        return text.upper(), True
    return text, False


def draw_captions(frame, chunks, t, font_path, center_y=CENTER_Y):
    active = None
    for i, c in enumerate(chunks):
        end = c[-1].end + HOLD
        if i + 1 < len(chunks):
            end = min(end, chunks[i + 1][0].start)
        if c[0].start <= t < end:
            active = c
            break
    if not active:
        return
    W, H = frame.size
    left, right = int(SAFE_LEFT * W), int(SAFE_RIGHT * W)
    parts = [_display(w) for w in active]
    line = " ".join(p[0] for p in parts)
    size = int(96 * W / 1080)
    while size > 20:
        f = _font(font_path, size)
        if f.getlength(line) <= right - left:
            break
        size -= 4
    f = _font(font_path, size)
    stroke = max(2, size // 12)
    space = f.getlength(" ")
    x = (left + right - f.getlength(line)) / 2
    y = center_y * H - size / 2
    d = ImageDraw.Draw(frame)
    for w, (text, always) in zip(active, parts):
        spoken = w.start <= t < (w.end + 0.05)
        colour = YELLOW if (always or spoken) else WHITE
        d.text((x, y), text, font=f, fill=colour, stroke_width=stroke, stroke_fill=(0, 0, 0))
        x += f.getlength(text) + space
