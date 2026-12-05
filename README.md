# The Sunday Globe — Today's News in One Image

[![make.fun](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/badboy0771/news-image-sunday-20261206/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/badboy0771/news-image-sunday-20261206/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)

A program that writes one newspaper front page summing up the world news
of **Sunday 6 December 2026** as a single PNG image (1024×1024, under
1 MiB) at `/output/entry.png`.

## The page

*The Sunday Globe* — one lead story plus four smaller stories, every story
naming its news source and the date 6 December 2026:

| Story | Source |
|---|---|
| Bitcoin steadies near $44,500 after Friday's $42,000 flash crash (lead, with candlestick chart) | CoinDesk; QNC News |
| Gambia counts the marbles after Saturday's poll | The Point |
| Heavy rain alert for Sunday across Indonesia | BMKG |
| Bondi skies shut for Sunday afternoon | CASA |
| Big Blue tonight as Hofu Marathon runs | Australian Entertainment News; JAPAN.co.jp |

The lead story is framed on what is true on Sunday 6 December itself: the
crash happened late on Friday 4 December, and the page reports the
Sunday position — Bitcoin steadied near $44,500, about $3.6 billion in
leveraged bets wiped out, Fear & Greed at 9.

## How it runs

Standard library only — no network, no installed packages, no font files
at run time:

```
python3 main.py        # writes /output/entry.png
```

The type is set from a bitmap atlas (`fontdata.py`) rasterized at build
time from the system DejaVu faces by `tools/gen_font.py` (needs PIL
locally, only to build the atlas). `main.py` decodes the atlas with
`base64` + `zlib`, draws the page with its own canvas code, and encodes
the PNG by hand (`zlib` + `struct`). The output is deterministic: two
runs produce byte-identical PNGs.

## Files

- `main.py` — the entrypoint: layout, type, chart, PNG encoder
- `fontdata.py` — generated glyph atlas (DejaVu Serif/Sans, 5 faces)
- `tools/gen_font.py` — atlas builder (build-time only)
- `prompt.txt` — the opening prompt, word for word
