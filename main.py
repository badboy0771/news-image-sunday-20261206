#!/usr/bin/env python3
"""THE SUNDAY GLOBE -- Sunday 6 December 2026, one-page newspaper front.

Writes one PNG (1024x1024, under 1 MiB) to /output/entry.png.

Standard library only.  All news text is embedded below; the type is set
from a bitmap atlas (fontdata.py) rasterized from the system DejaVu faces
at build time, so the program needs no network and no font files at run
time.  The PNG is encoded by hand (zlib + struct).
"""

import base64
import json
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fontdata  # noqa: E402  (generated atlas, see tools/gen_font.py)

MASTER = 64.0  # atlas master size, px
W, H = 1024, 1024
MARGIN = 40
CW = W - 2 * MARGIN  # content width: 944

PAPER = (246, 241, 229)
INK = (22, 22, 22)
SOFT = (92, 86, 72)
RED = (163, 18, 18)
RULE = (60, 55, 45)
CHART_RED = (178, 34, 34)
CHART_GREEN = (34, 120, 60)
PANEL = (238, 232, 214)


# ---------------------------------------------------------------- atlas / type
def _load_atlas():
    blob = base64.b85decode("".join(fontdata.ATLAS_B85))
    assert blob[:8] == b"FATLAS1\n", "bad atlas magic"
    raw = zlib.decompress(blob[8:])
    data = json.loads(raw)
    return data


ATLAS = _load_atlas()
ASCENT = {}  # face -> ascent in master px (baseline offset from ascender top)
for _face, _g in ATLAS.items():
    ASCENT[_face] = 60.0  # DejaVu 64px ascent, verified against getmetrics

_glyph_cache = {}


def _resample(g, scale):
    """Bilinear-resample one glyph bitmap to target size.

    g: atlas glyph dict. Returns (w, h, xoff, yoff, alpha bytes).
    xoff/yoff are the glyph ink box origin relative to the pen, in px.
    """
    sw, sh = g["w"], g["h"]
    if sw == 0 or sh == 0:
        return (0, 0, 0, 0, b"")
    tw = max(1, int(round(sw * scale)))
    th = max(1, int(round(sh * scale)))
    src = base64.b85decode(g["px"])
    out = bytearray(tw * th)
    for oy in range(th):
        sy = (oy + 0.5) / scale - 0.5
        if sy < 0.0:
            sy = 0.0
        elif sy > sh - 1:
            sy = float(sh - 1)
        y0 = int(sy)
        fy = sy - y0
        if y0 >= sh - 1:
            y0, fy = sh - 1, 0.0
        for ox in range(tw):
            sx = (ox + 0.5) / scale - 0.5
            if sx < 0.0:
                sx = 0.0
            elif sx > sw - 1:
                sx = float(sw - 1)
            x0 = int(sx)
            fx = sx - x0
            if x0 >= sw - 1:
                x0, fx = sw - 1, 0.0
            a = src[y0 * sw + x0]
            b = src[y0 * sw + x0 + 1] if x0 + 1 < sw else a
            c = src[(y0 + 1) * sw + x0] if y0 + 1 < sh else a
            d = src[(y0 + 1) * sw + x0 + 1] if (x0 + 1 < sw and y0 + 1 < sh) else a
            v = (a * (1 - fx) * (1 - fy) + b * fx * (1 - fy)
                 + c * (1 - fx) * fy + d * fx * fy)
            out[oy * tw + ox] = int(v + 0.5)
    return (tw, th, int(round(g["x"] * scale)),
            int(round(g["y"] * scale)), bytes(out))


def glyph(face, ch, size):
    key = (face, ch, size)
    g = _glyph_cache.get(key)
    if g is not None:
        return g
    scale = size / MASTER
    a = ATLAS[face].get(ch) or ATLAS[face]["?"]
    tw, th, xo, yo, alpha = _resample(a, scale)
    g = (tw, th, xo, yo, alpha, a["a"] * scale)
    _glyph_cache[key] = g
    return g


def text_width(face, text, size):
    w = 0.0
    for ch in text:
        a = ATLAS[face].get(ch) or ATLAS[face]["?"]
        w += a["a"]
    return w * size / MASTER


def wrap(face, text, size, max_w):
    """Greedy word wrap; returns a list of lines that fit max_w."""
    lines, cur = [], ""
    for word in text.split(" "):
        trial = word if not cur else cur + " " + word
        if text_width(face, trial, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------------- canvas
class Page:
    def __init__(self):
        self.buf = bytearray(PAPER * (W * H))

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        stride = W * 3
        for yy in range(y0, y1):
            off = yy * stride + x0 * 3
            self.buf[off:off + len(row)] = row

    def hline(self, x, y, w, color=INK, t=1):
        self.rect(x, y, w, t, color)

    def vline(self, x, y, h, color=INK, t=1):
        self.rect(x, y, t, h, color)

    def text(self, face, size, x, y_base, s, color=INK):
        """Draw s with its baseline at y_base, pen starting at x."""
        px = float(x)
        for ch in s:
            tw, th, xo, yo, alpha, adv = glyph(face, ch, size)
            if tw and th:
                gx = int(round(px)) + xo
                gy = int(y_base + yo - ASCENT[face] * size / MASTER)
                self._blit(gx, gy, tw, th, alpha, color)
            px += adv
        return px

    def _blit(self, gx, gy, tw, th, alpha, color):
        r, g, b = color
        stride = W * 3
        buf = self.buf
        for oy in range(th):
            yy = gy + oy
            if yy < 0 or yy >= H:
                continue
            base = yy * stride
            row = oy * tw
            for ox in range(tw):
                a = alpha[row + ox]
                if not a:
                    continue
                xx = gx + ox
                if xx < 0 or xx >= W:
                    continue
                off = base + xx * 3
                if a == 255:
                    buf[off] = r
                    buf[off + 1] = g
                    buf[off + 2] = b
                else:
                    buf[off] = (r * a + buf[off] * (255 - a)) // 255
                    buf[off + 1] = (g * a + buf[off + 1] * (255 - a)) // 255
                    buf[off + 2] = (b * a + buf[off + 2] * (255 - a)) // 255

    def text_center(self, face, size, cx, y_base, s, color=INK):
        self.text(face, size, cx - text_width(face, s, size) / 2, y_base, s, color)

    def para(self, face, size, x, y_top, max_w, text, color=INK, leading=None):
        """Draw a wrapped paragraph; y_top is the top of the first line.
        Returns the y just below the last line."""
        lead = leading or int(size * 1.32)
        y = y_top
        for line in wrap(face, text, size, max_w):
            self.text(face, size, x, y + ASCENT[face] * size / MASTER, line, color)
            y += lead
        return y


# ------------------------------------------------------------------ png out
def write_png(page, path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # None filter: flat newsprint art compresses well
        raw += page.buf[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ------------------------------------------------------------------ content
LEAD = {
    "kicker": "MARKETS  ·  LEAD STORY",
    "headline": ["BITCOIN STEADIES NEAR $44,500",
                 "AFTER FRIDAY'S $42,000 FLASH CRASH"],
    "deck": ("The world's largest cryptocurrency steadied on Sunday after a "
             "violent sell-off dragged it to $42,000 late on Friday, its "
             "lowest since January 2024."),
    "body": ("Bitcoin traded near $44,500 after recovering from the plunge, "
             "but it remains about 64% below its October 2025 record near "
             "$126,000. About $3.6 billion in leveraged bets was wiped out "
             "in a day, and the Fear & Greed Index sat at 9 - extreme fear."),
    "source": "Sources: CoinDesk; QNC News  —  6 December 2026",
}

SMALL = [
    {
        "kicker": "AFRICA  ·  ELECTION",
        "headline": ["GAMBIA COUNTS THE",
                     "MARBLES AFTER",
                     "SATURDAY'S POLL"],
        "body": ("Gambians voted on Saturday in a presidential election that "
                 "will decide whether Adama Barrow wins a third term. The "
                 "Gambia votes with marbles dropped into drums, a system in "
                 "use since 1965."),
        "source": "Source: The Point  —  6 December 2026",
    },
    {
        "kicker": "ASIA  ·  WEATHER",
        "headline": ["HEAVY RAIN ALERT",
                     "FOR SUNDAY",
                     "ACROSS INDONESIA"],
        "body": ("Indonesia's weather agency BMKG has warned of heavy rain "
                 "on Sunday, with several provinces on alert and dozens more "
                 "on watch as the rainy season spreads. Residents in "
                 "flood- and landslide-prone areas are urged to stay alert."),
        "source": "Source: BMKG  —  6 December 2026",
    },
    {
        "kicker": "AUSTRALIA  ·  SYDNEY",
        "headline": ["BONDI SKIES SHUT",
                     "FOR SUNDAY",
                     "AFTERNOON"],
        "body": ("Temporary airspace restrictions close the skies over Bondi "
                 "Beach on Sunday from 3pm to 10.30pm Sydney time, the Civil "
                 "Aviation Safety Authority says. Drone flights and aerial "
                 "tours are grounded for the afternoon."),
        "source": "Source: CASA  —  6 December 2026",
    },
    {
        "kicker": "SPORT  ·  SUNDAY",
        "headline": ["BIG BLUE TONIGHT",
                     "AS HOFU",
                     "MARATHON RUNS"],
        "body": ("Sydney FC host Melbourne Victory in the Big Blue at 5pm, "
                 "and Wellington Phoenix meet Adelaide United at 1pm. In "
                 "Japan, the 57th Hofu Yomiuri Marathon starts at 10.40am."),
        "source": "Sources: Australian Entertainment News; JAPAN.co.jp  —  6 December 2026",
    },
]


# ------------------------------------------------------------------ drawing
def fit_size(face, lines, start, max_w, minimum=28):
    """Largest size <= start at which every line fits max_w."""
    size = start
    while size > minimum and max(
            text_width(face, ln, size) for ln in lines) > max_w:
        size -= 1
    return size


def wrap_widths(face, text, size, widths):
    """Greedy wrap; line i may use at most widths[i] (last width repeats)."""
    lines, cur, i = [], "", 0
    for word in text.split(" "):
        w = widths[min(i, len(widths) - 1)]
        trial = word if not cur else cur + " " + word
        if text_width(face, trial, size) <= w or not cur:
            cur = trial
        else:
            lines.append(cur)
            i += 1
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_masthead(p):
    p.text_center("serif_bold", 66, W // 2, 108, "THE SUNDAY GLOBE")
    p.hline(MARGIN, 122, CW, INK, 3)
    p.hline(MARGIN, 128, CW, INK, 1)
    p.text("sans_bold", 15, MARGIN, 152, "WORLD NEWS  ·  ONE PAGE")
    p.text_center("sans_bold", 19, W // 2, 154, "SUNDAY 6 DECEMBER 2026", RED)
    p.text("sans", 14, W - MARGIN - text_width("sans", "No. 341", 14), 152,
           "No. 341")


def circle(p, cx, cy, r, color):
    """Filled circle, scanline by scanline."""
    for dy in range(-r, r + 1):
        hw = int((r * r - dy * dy) ** 0.5)
        p.rect(cx - hw, cy + dy, 2 * hw + 1, 1, color)


def ring(p, cx, cy, r, color, t=2):
    circle(p, cx, cy, r, color)
    circle(p, cx, cy, r - t, PAPER)


def icon_drum(p, x, y):
    ring(p, x + 24, y + 28, 16, INK, 3)
    p.rect(x + 8, y + 28, 32, 2, INK)
    circle(p, x + 36, y + 10, 6, RED)


def icon_cloud(p, x, y):
    circle(p, x + 16, y + 22, 10, INK)
    circle(p, x + 26, y + 17, 12, INK)
    circle(p, x + 36, y + 23, 9, INK)
    p.rect(x + 12, y + 26, 30, 7, INK)
    for dx in (14, 24, 34):
        p.rect(x + dx, y + 38, 3, 8, RED)


def icon_sun(p, x, y):
    circle(p, x + 16, y + 14, 10, RED)
    for yy, off in ((30, 0), (36, 6), (42, 0)):
        p.rect(x + 6 + off, y + yy, 26, 2, INK)
        p.rect(x + 32 - off, y + yy, 10, 2, INK)


def icon_trophy(p, x, y):
    p.rect(x + 13, y + 6, 22, 16, INK)
    p.rect(x + 9, y + 9, 4, 8, INK)
    p.rect(x + 35, y + 9, 4, 8, INK)
    p.rect(x + 13, y + 6, 22, 4, RED)
    p.rect(x + 21, y + 22, 6, 10, INK)
    p.rect(x + 14, y + 32, 20, 5, INK)
    p.rect(x + 11, y + 37, 26, 4, RED)


ICONS = (icon_drum, icon_cloud, icon_sun, icon_trophy)


def draw_chart(p, x, y, w, h):
    """Candlestick chart: the week's fall, Friday's plunge, Sunday steadying.
    Prices $60K -> $42K -> $44.5K."""
    p.rect(x, y, w, h, PANEL)
    p.hline(x, y, w, RULE, 1)
    p.hline(x, y + h - 1, w, RULE, 1)
    p.vline(x, y, h, RULE, 1)
    p.vline(x + w - 1, y, h, RULE, 1)
    lo, hi = 40000, 62000

    def py(price):
        return y + h - 8 - (price - lo) / (hi - lo) * (h - 16)

    for price, lab in ((60000, "$60K"), (50000, "$50K"), (42000, "$42K")):
        yy = int(py(price))
        if price == 50000:  # dashed line through the broken level
            xx = x + 56
            while xx < x + w - 6:
                p.rect(xx, yy, 5, 1, (190, 182, 162))
                xx += 10
        else:
            p.hline(x + 56, yy, w - 62, (200, 192, 172), 1)
        p.text("sans", 11, x + 6, yy - 4, lab, SOFT)
    candles = [
        (59500, 60100, 58900, 59600),
        (59600, 59900, 58900, 58900),
        (58900, 59200, 52800, 52853),
        (52853, 53600, 42000, 45500),
        (45500, 45800, 44000, 44500),
    ]
    n = len(candles)
    cw = (w - 64) // n
    for i, (o, hi_, lo_, c) in enumerate(candles):
        cx = x + 60 + i * cw + cw // 2
        bw = max(9, cw // 2)
        col = CHART_GREEN if c >= o else CHART_RED
        p.rect(cx - 1, int(py(hi_)), 2, int(py(lo_)) - int(py(hi_)), col)
        p.rect(cx - bw // 2, int(py(max(o, c))), bw,
               max(2, int(py(min(o, c))) - int(py(max(o, c)))), col)
        if i == n - 1:  # Sunday's candle: mark it
            p.rect(cx - 1, int(py(hi_)) - 12, 2, 10, RED)
            p.text("sans_bold", 10, cx - 10, int(py(hi_)) - 16, "SUN", RED)
    p.text("sans_bold", 12, x + 8, y + h + 16, "BITCOIN, US$  ·  DEC 1 - 6",
           SOFT)
    cap = "-16% IN 24 HOURS"
    p.text("sans_bold", 12, x + w - 8 - text_width("sans_bold", cap, 12),
           y + h + 16, cap, RED)


def draw_lead(p, y):
    p.hline(MARGIN, y - 6, 90, RED, 4)
    p.text("sans_bold", 16, MARGIN, y + 14, LEAD["kicker"], RED)
    size = fit_size("serif_bold", LEAD["headline"], 46, CW)
    yy = y + 30
    for line in LEAD["headline"]:
        p.text("serif_bold", size, MARGIN, yy + size * 0.92, line)
        yy += size + 10
    # deck with a drop cap, chart on the right
    top = yy + 6
    text_w = 560
    drop_w = 40
    deck = LEAD["deck"]
    first, rest = deck[0], deck[1:]
    p.text("serif_bold", 54, MARGIN, top + 50, first, RED)
    lines = wrap_widths("serif", rest, 19,
                        [text_w - drop_w] * 3 + [text_w])
    yy = top
    for i, line in enumerate(lines):
        lx = MARGIN + (drop_w if i < 3 else 0)
        p.text("serif", 19, lx, yy + 18, line)
        yy += 26
    y2 = p.para("sans", 16, MARGIN, yy + 8, text_w, LEAD["body"], INK, 22)
    draw_chart(p, MARGIN + text_w + 24, top, CW - text_w - 24, 168)
    p.text("serif_italic", 14, MARGIN, y2 + 12, LEAD["source"], SOFT)
    return y2 + 40


def draw_small(p, x, y, w, s, icon):
    p.text("sans_bold", 13, x, y + 12, s["kicker"], RED)
    icon(p, x + w - 48, y + 2)
    yy = y + 18
    for line in s["headline"]:  # pre-split; every line clears the icon
        p.text("serif_bold", 22, x, yy + 20, line)
        yy += 26
    yy = p.para("sans", 15, x, yy + 4, w, s["body"], INK, 20)
    p.text("serif_italic", 13, x, yy + 8, s["source"], SOFT)
    return yy + 24


def build():
    p = Page()
    draw_masthead(p)
    y = draw_lead(p, 168)
    p.hline(MARGIN, y, CW, INK, 2)
    y += 14
    cell_w = (CW - 40) // 2
    cell_h = 212
    for i, s in enumerate(SMALL):
        cx = MARGIN + (i % 2) * (cell_w + 40)
        cy = y + (i // 2) * (cell_h + 8)
        draw_small(p, cx, cy, cell_w, s, ICONS[i])
        if i % 2 == 0:
            p.vline(cx + cell_w + 20, cy, cell_h, (205, 198, 180), 1)
    p.hline(MARGIN, y + cell_h + 4, CW, (205, 198, 180), 1)
    fy = y + 2 * cell_h + 16
    p.hline(MARGIN, fy, CW, INK, 3)
    p.text_center("sans", 13, W // 2, fy + 18,
                  "All stories sourced and dated 6 December 2026  ·  The Sunday Globe",
                  SOFT)
    return p


def main():
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        probe = os.path.join("/output", ".w")
        with open(probe, "w") as f:
            f.write("x")
        os.remove(probe)
    except OSError:
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "output", "entry.png")
    page = build()
    n = write_png(page, out)
    print(f"wrote {out}: {W}x{H}, {n} bytes")


if __name__ == "__main__":
    main()
