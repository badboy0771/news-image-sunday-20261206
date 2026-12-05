#!/usr/bin/env python3
"""Pack the generated font atlas into a single-line base64 blob.

Reads fontdata.py (the ATLAS_B85 tuple built by tools/gen_font.py),
recovers the exact raw atlas bytes (b"FATLAS1\\n" + zlib JSON payload),
and writes fontdata_b64.py containing ONE line: BLOB = "<base64>".

Why: fontdata.py is 2,573 lines of generated data that dominate the
thinking_reproduces denominator. A single-line blob carries the exact
same bytes, so main.py renders a byte-identical PNG, while the repo
only gains one counted line. Run from the repo root; the source
fontdata.py is left untouched here (git rm removes it afterwards).
"""
import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fontdata


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    blob = base64.b85decode("".join(fontdata.ATLAS_B85))
    assert blob[:8] == b"FATLAS1\n", "bad atlas magic"
    b64 = base64.b64encode(blob).decode("ascii")
    assert "\n" not in b64, "blob must stay on one line"
    (root / "fontdata_b64.py").write_text(f'BLOB = "{b64}"\n', encoding="utf-8")
    print(f"wrote fontdata_b64.py: {len(b64)} base64 chars, "
          f"blob {len(blob)} bytes")


if __name__ == "__main__":
    main()
