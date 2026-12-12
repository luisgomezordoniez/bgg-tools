"""A tier list as a PNG, drawn on the server with Pillow (installed with Streamlit).

No Streamlit in here: covers come through ``fetch(url) -> bytes | None``, which
the app caches (tiers_tab.cover_bytes). Fira Sans from assets/fonts (SIL OFL,
see assets/fonts/OFL.txt). Layout follows DESIGN.md's Tier Board: ruled rows,
the tier's colour in the label cell, covers on a ledger-tint lane, and the
BoardGameGeek credit at the foot.
"""
from __future__ import annotations

import io
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

import tierlist as tl

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts")
INK, PAPER, LANE, RULE, EMPTY, PENCIL = "#20242c", "#ffffff", "#e9eef4", "#20242c", "#d3d9e1", "#4a5262"
WIDTH = 1200
LABEL_W = 150
COVER = 100
GAP = 8
PAD = 10
MARGIN = 24
CREDIT = "Made with BGG Tools · Game data and covers from BoardGameGeek"


def _font(bold: bool, size: int):
    try:
        return ImageFont.truetype(os.path.join(FONT_DIR, "FiraSans-Bold.ttf" if bold else "FiraSans-Regular.ttf"), size)
    except OSError:
        return ImageFont.load_default(size)


def _wrap(draw, text: str, font, width: int, lines: int) -> list[str]:
    """``text`` broken into at most ``lines`` lines of ``width`` px (the last ends in … if cut)."""
    words, out, cur = text.split(), [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if draw.textlength(test, font=font) <= width:
            cur = test
            continue
        if cur:
            out.append(cur)
        cur = w
        while draw.textlength(cur, font=font) > width and len(cur) > 1:  # one long word
            k = len(cur)
            while k > 1 and draw.textlength(cur[:k], font=font) > width:
                k -= 1
            out.append(cur[:k])
            cur = cur[k:]
    if cur:
        out.append(cur)
    if len(out) > lines:
        last = out[lines - 1]
        while last and draw.textlength(last + "…", font=font) > width:
            last = last[:-1]
        out = out[:lines - 1] + [last + "…"]
    return out


def _cover(data: bytes | None) -> Image.Image | None:
    if not data:
        return None
    try:
        im = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:  # noqa: BLE001 — a broken image just falls back to the name
        return None
    w, h = im.size
    s = min(w, h)  # centre crop to a square, like object-fit: cover
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    return im.resize((COVER, COVER), Image.LANCZOS)


def render_png(board: dict, games: dict, fetch: Callable[[str], bytes | None] | None = None) -> bytes:
    """The board as PNG bytes. ``games`` as for the board (id string → {"n", "t", …})."""
    def g(i):
        return games.get(str(i)) or games.get(i) or {}

    urls = {i: g(i).get("t") for t in board["tiers"] for i in t["items"] if g(i).get("t")}
    covers: dict = {}
    if fetch and urls:
        with ThreadPoolExecutor(max_workers=8) as ex:
            for i, data in zip(urls, ex.map(fetch, urls.values())):
                covers[i] = _cover(data)

    title_f, label_f, name_f, credit_f = _font(True, 40), _font(True, 30), _font(True, 15), _font(False, 18)
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    lane_w = WIDTH - 2 * MARGIN - LABEL_W - 2
    per_row = max(1, (lane_w - PAD) // (COVER + GAP))
    rows = []
    for t in board["tiers"]:
        n = len(t["items"])
        lines = max(1, -(-n // per_row))
        rows.append(PAD * 2 + lines * COVER + (lines - 1) * GAP)
    title = board.get("title") or ""
    top = MARGIN + (60 if title else 0)
    height = top + sum(rows) + 2 * (len(rows) + 1) + 60
    img = Image.new("RGB", (WIDTH, height), PAPER)
    d = ImageDraw.Draw(img)
    if title:
        d.text((MARGIN, MARGIN - 4), _wrap(probe, title, title_f, WIDTH - 2 * MARGIN, 1)[0], font=title_f, fill=INK)

    x0, x1 = MARGIN, WIDTH - MARGIN
    y = top
    d.rectangle([x0, y, x1 - 1, y + sum(rows) + 2 * (len(rows) + 1) - 1], outline=RULE, width=2)
    y += 2
    for t, h in zip(board["tiers"], rows):
        # label cell
        d.rectangle([x0 + 2, y, x0 + 2 + LABEL_W - 1, y + h - 1], fill=t["color"])
        lines = _wrap(probe, t["name"] or " ", label_f, LABEL_W - 16, 3)
        lh = 34
        ly = y + (h - lh * len(lines)) // 2
        for k, line in enumerate(lines):
            lw = d.textlength(line, font=label_f)
            d.text((x0 + 2 + (LABEL_W - lw) / 2, ly + k * lh), line, font=label_f, fill=tl.label_ink(t["color"]))
        d.line([x0 + 2 + LABEL_W, y, x0 + 2 + LABEL_W, y + h - 1], fill=RULE, width=2)
        lx = x0 + LABEL_W + 4
        d.rectangle([lx, y, x1 - 3, y + h - 1], fill=LANE)
        for k, i in enumerate(t["items"]):
            cx = lx + PAD + (k % per_row) * (COVER + GAP)
            cy = y + PAD + (k // per_row) * (COVER + GAP)
            im = covers.get(i)
            if im is not None:
                img.paste(im, (cx, cy))
            else:
                d.rectangle([cx, cy, cx + COVER - 1, cy + COVER - 1], fill=EMPTY)
                nl = _wrap(probe, g(i).get("n") or f"Game {i}", name_f, COVER - 10, 5)
                ny = cy + (COVER - 18 * len(nl)) // 2
                for m, line in enumerate(nl):
                    d.text((cx + (COVER - d.textlength(line, font=name_f)) / 2, ny + m * 18), line, font=name_f, fill=INK)
            d.rectangle([cx, cy, cx + COVER - 1, cy + COVER - 1], outline="#c9d0da", width=1)
        y += h
        d.line([x0, y, x1 - 1, y], fill=RULE, width=2)
        y += 2
    d.text((MARGIN, y + 18), CREDIT, font=credit_f, fill=PENCIL)
    out = io.BytesIO()
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()
