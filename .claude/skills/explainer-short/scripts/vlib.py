"""Shared style sheet and drawing library for vertical explainer shorts.

Every scene imports this so the whole video looks like one piece.
Canvas: 1080x1920 (9:16), 30 fps. Works for YouTube Shorts, Instagram Reels
and Facebook Reels.
"""
import math, os
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30

# --- Safe zones -------------------------------------------------------------
# Platform UI (title bar, captions, like/share buttons, description) covers
# the edges. Keep every important element inside SAFE.
SAFE = dict(left=70, right=W - 170, top=250, bottom=H - 420)
# Visual area (drawings) and caption band, both inside SAFE.
# The kicker title() sits at y~330, so start drawings at y~400.
VISUAL = (SAFE["left"], 400, SAFE["right"], 1130)
CAPTION_BOX = (SAFE["left"], 1170, SAFE["right"], SAFE["bottom"])

# --- Style sheet ------------------------------------------------------------
STYLE = {
    "bg": (15, 23, 42),          # deep navy
    "bg2": (30, 41, 59),         # panels
    "fg": (241, 245, 249),       # main text
    "muted": (148, 163, 184),    # secondary text
    "accent": (56, 189, 248),    # sky blue
    "accent2": (250, 204, 21),   # yellow highlight
    "good": (74, 222, 128),
    "bad": (248, 113, 113),
    "radius": 28,
    "line": 8,
}

_FONT_CANDIDATES = {
    "bold": ["/usr/share/fonts/opentype/inter/Inter-Bold.otf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "semibold": ["/usr/share/fonts/opentype/inter/Inter-SemiBold.otf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "regular": ["/usr/share/fonts/opentype/inter/Inter-Regular.otf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
}
_cache = {}


def font(size, weight="bold"):
    key = (size, weight)
    if key not in _cache:
        for p in _FONT_CANDIDATES[weight]:
            if os.path.exists(p):
                _cache[key] = ImageFont.truetype(p, size)
                break
        else:
            _cache[key] = ImageFont.load_default(size)
    return _cache[key]


# --- Timing helpers ---------------------------------------------------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, start, dur):
    """0..1 progress of an animation that starts at `start` and lasts `dur` s."""
    return clamp((t - start) / dur) if dur > 0 else float(t >= start)


def ease_out(p):
    return 1 - (1 - p) ** 3


def ease_in_out(p):
    return 3 * p * p - 2 * p * p * p


def pop(p):
    """Overshoot ease for things that pop in."""
    s = 1.7
    p -= 1
    return p * p * ((s + 1) * p + s) + 1


def lerp(a, b, p):
    return a + (b - a) * p


def mix(c1, c2, p):
    return tuple(int(lerp(a, b, p)) for a, b in zip(c1, c2))


# --- Canvas -----------------------------------------------------------------
def new_frame():
    img = Image.new("RGB", (W, H), STYLE["bg"])
    d = ImageDraw.Draw(img)
    # subtle top-to-bottom gradient
    for y in range(0, H, 8):
        c = mix(STYLE["bg"], (8, 12, 26), y / H)
        d.rectangle([0, y, W, y + 8], fill=c)
    return img


def fade_alpha(t, dur, fin=0.4, fout=0.4):
    """Scene-level fade in/out multiplier."""
    return clamp(min(t / fin if fin else 1, (dur - t) / fout if fout else 1))


def dim(img, a):
    """Darken whole frame toward bg by (1-a); used for scene fades."""
    if a >= 1:
        return img
    return Image.blend(Image.new("RGB", img.size, STYLE["bg"]), img, clamp(a))


# --- Text -------------------------------------------------------------------
def wrap(text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if fnt.getlength(test) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def text_center(d, xy, text, size=64, weight="bold", fill=None, max_w=None,
                line_gap=1.2):
    """Draw wrapped text centred on (x, y). Returns bounding box."""
    fnt = font(size, weight)
    fill = fill or STYLE["fg"]
    max_w = max_w or (SAFE["right"] - SAFE["left"])
    lines = wrap(text, fnt, max_w)
    lh = int(size * line_gap)
    total = lh * len(lines)
    x, y = xy
    y0 = y - total / 2
    for i, ln in enumerate(lines):
        d.text((x, y0 + i * lh + lh / 2), ln, font=fnt, fill=fill, anchor="mm")
    return (x - max_w / 2, y0, x + max_w / 2, y0 + total)


def caption(img, text, t, start=0.3, size=66, highlight=None):
    """The standard caption in the caption band. Slides up and fades in.
    `highlight`: a word (or phrase) drawn in the accent2 colour."""
    p = ease_out(prog(t, start, 0.5))
    if p <= 0:
        return
    layer = Image.new("RGB", img.size, (0, 0, 0))
    mask = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(layer)
    md = ImageDraw.Draw(mask)
    x0, y0, x1, y1 = CAPTION_BOX
    fnt = font(size)
    max_w = (x1 - x0) - 80
    lines = wrap(text, fnt, max_w)
    while len(lines) > 4 and size > 44:  # shrink to fit 4 lines
        size -= 4
        fnt = font(size)
        lines = wrap(text, fnt, max_w)
    lh = int(size * 1.22)
    bh = lh * len(lines) + 70
    cy = (y0 + y1) / 2 + (1 - p) * 40
    box = [x0, cy - bh / 2, x1, cy + bh / 2]
    d.rounded_rectangle(box, STYLE["radius"], fill=STYLE["bg2"])
    md.rounded_rectangle(box, STYLE["radius"], fill=int(235 * p))
    hl = set((highlight or "").lower().split())
    for i, ln in enumerate(lines):
        y = cy - bh / 2 + 35 + i * lh + lh / 2
        # draw word by word for highlighting
        words = ln.split()
        widths = [fnt.getlength(w + " ") for w in words]
        x = (x0 + x1) / 2 - (sum(widths) - fnt.getlength(" ")) / 2
        for w, wd in zip(words, widths):
            col = STYLE["accent2"] if w.lower().strip(".,!?:;") in hl else STYLE["fg"]
            d.text((x, y), w, font=fnt, fill=col, anchor="lm")
            md.text((x, y), w, font=fnt, fill=int(255 * p), anchor="lm")
            x += wd
    img.paste(layer, (0, 0), mask)


def title(d, text, t, start=0.0, y=330, size=54, color=None):
    """Small kicker title at the top of the visual area."""
    p = ease_out(prog(t, start, 0.5))
    c = mix(STYLE["bg"], color or STYLE["accent"], p)
    text_center(d, (W_C(), y - (1 - p) * 20), text.upper(), size=size,
                weight="semibold", fill=c)


def W_C():
    """Horizontal centre of the safe area (slightly left of frame centre)."""
    return (SAFE["left"] + SAFE["right"]) // 2


# --- Shapes -----------------------------------------------------------------
def card(d, box, fill=None, outline=None, width=0, radius=None):
    d.rounded_rectangle(box, radius or STYLE["radius"], fill=fill or STYLE["bg2"],
                        outline=outline, width=width)


def scaled_box(cx, cy, w, h, s):
    return [cx - w * s / 2, cy - h * s / 2, cx + w * s / 2, cy + h * s / 2]


def checkmark(d, cx, cy, r, p, color=None):
    """Animated check (p 0..1) inside a circle."""
    color = color or STYLE["good"]
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=STYLE["line"])
    pts = [(cx - r * .45, cy), (cx - r * .1, cy + r * .35), (cx + r * .5, cy - r * .35)]
    seg1 = clamp(p * 2)
    seg2 = clamp(p * 2 - 1)
    if seg1 > 0:
        a, b = pts[0], pts[1]
        d.line([a, (lerp(a[0], b[0], seg1), lerp(a[1], b[1], seg1))], fill=color,
               width=STYLE["line"] + 4, joint="curve")
    if seg2 > 0:
        a, b = pts[1], pts[2]
        d.line([a, (lerp(a[0], b[0], seg2), lerp(a[1], b[1], seg2))], fill=color,
               width=STYLE["line"] + 4, joint="curve")


def arrow(d, a, b, p=1.0, color=None, width=None):
    color = color or STYLE["accent"]
    width = width or STYLE["line"]
    ex, ey = lerp(a[0], b[0], p), lerp(a[1], b[1], p)
    d.line([a, (ex, ey)], fill=color, width=width)
    if p > 0.05:
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        L = width * 3.5
        for s in (-1, 1):
            d.line([(ex, ey), (ex - L * math.cos(ang + s * .5), ey - L * math.sin(ang + s * .5))],
                   fill=color, width=width)


def bar(d, box, p, color=None):
    """Progress bar filling to p."""
    x0, y0, x1, y1 = box
    r = (y1 - y0) / 2
    d.rounded_rectangle(box, r, fill=STYLE["bg2"])
    if p > 0:
        d.rounded_rectangle([x0, y0, x0 + max(2 * r, (x1 - x0) * p), y1], r,
                            fill=color or STYLE["accent"])


def phone(d, cx, cy, w=420, h=820, s=1.0):
    """Phone outline. Returns inner screen box."""
    box = scaled_box(cx, cy, w, h, s)
    d.rounded_rectangle(box, int(56 * s), fill=(2, 6, 23), outline=STYLE["muted"], width=6)
    inset = 22 * s
    scr = [box[0] + inset, box[1] + inset * 2.5, box[2] - inset, box[3] - inset * 2.5]
    d.rounded_rectangle(scr, int(30 * s), fill=STYLE["bg2"])
    return scr


def dot_grid(d, t, color=None, spacing=90):
    """Slowly drifting background dots for texture."""
    color = color or (30, 41, 59)
    off = (t * 12) % spacing
    for y in range(-spacing, H + spacing, spacing):
        for x in range(0, W + spacing, spacing):
            d.ellipse([x - 3, y + off - 3, x + 3, y + off + 3], fill=color)
