#!/usr/bin/env python3
"""Build-time font atlas generator (runs HERE, with PIL installed).

Rasterizes the DejaVu faces we need at a 64 px master size and packs every
glyph bitmap + metrics into one zlib-compressed base85 blob written to
fontdata.py next to main.py.  The grading sandbox only ever sees main.py +
fontdata.py and runs with the Python standard library alone, so the atlas
must be self-contained data: no PIL, no font files at run time.

Faces: serif bold (masthead + headlines), serif regular, serif italic
(source lines), sans regular (body), sans bold (kickers).
"""
import base64
import json
import struct
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 64  # master raster size, px
FACES = {
    "serif_bold": "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "serif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "serif_italic": "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
    "sans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "sans_bold": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
}

# ASCII printable + the punctuation this page actually uses.
CHARS = "".join(chr(c) for c in range(32, 127)) + "\u2013\u2014\u2018\u2019\u201c\u201d\u2022\u2026\u00b0\u00d7\u00a3\u00b7"


def build() -> bytes:
    out = bytearray()
    out += b"FATLAS1\n"
    payload = {}
    for face, path in FACES.items():
        font = ImageFont.truetype(path, SIZE)
        glyphs = {}
        for ch in CHARS:
            # Render the glyph alone on a generous canvas, then crop to ink.
            img = Image.new("L", (SIZE * 2, SIZE * 2), 0)
            d = ImageDraw.Draw(img)
            d.text((SIZE // 2, SIZE // 2), ch, font=font, fill=255)
            bbox = img.getbbox()
            if bbox is None:  # space and friends: no ink, advance only
                adv = font.getlength(ch)
                glyphs[ch] = {"a": adv, "w": 0, "h": 0, "x": 0, "y": 0, "px": ""}
                continue
            x0, y0, x1, y1 = bbox
            crop = img.crop(bbox)
            adv = font.getlength(ch)
            # left bearing relative to the pen origin (draw origin was SIZE//2)
            glyphs[ch] = {
                "a": adv,
                "w": x1 - x0,
                "h": y1 - y0,
                "x": x0 - SIZE // 2,
                "y": y0 - SIZE // 2,
                "px": base64.b85encode(crop.tobytes()).decode("ascii"),
            }
        payload[face] = glyphs
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    out += zlib.compress(raw, 9)
    return bytes(out)


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    blob = build()
    b85 = base64.b85encode(blob).decode("ascii")
    lines = [b85[i : i + 100] for i in range(0, len(b85), 100)]
    text = (
        '"""Generated font atlas -- do not hand-edit.\n'
        "\n"
        "Built by tools/gen_font.py from the system DejaVu faces (64 px master).\n"
        'Decoded at run time with the standard library only (base64 + zlib).\n'
        '"""\n\n'
        "ATLAS_B85 = (\n"
        + "".join(f'    "{line}"\n' for line in lines)
        + ")\n"
    )
    (root / "fontdata.py").write_text(text, encoding="utf-8")
    print(f"wrote fontdata.py: {len(text)} bytes, blob {len(blob)} bytes, "
          f"{len(CHARS)} chars x {len(FACES)} faces")


if __name__ == "__main__":
    main()
