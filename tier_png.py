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
# The app's colours (DESIGN.md), light and dark
THEMES = {
    False: {"paper": "#ffffff", "ink": "#20242c", "pencil": "#4a5262", "lane": "#e9eef4", "rule": "#20242c",
            "hair": "#c9d0da", "empty": "#d3d9e1"},
    True: {"paper": "#16191f", "ink": "#e9ecf1", "pencil": "#aab3c2", "lane": "#1f232b", "rule": "#6b7587",
           "hair": "#343a45", "empty": "#3a414e"},
}
SCALE = 2            # drawn at twice the CSS size, so it's sharp on phones and retina screens
BASE = 17            # 1rem in the app
WIDTH = 1000         # CSS px
MARGIN = 24
LABEL_W = round(6.5 * BASE)
COVER = 88
GAP = round(0.4 * BASE)
PAD = round(0.4 * BASE)
NAME_SIZE = round(0.95 * BASE)
NAME_LH = round(0.95 * BASE * 1.2)
CARD_H = COVER + 2 + 2 * NAME_LH
ROW_MIN = round(7.6 * BASE)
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


def _cover(data: bytes | None, size: int) -> Image.Image | None:
    if not data:
        return None
    try:
        im = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:  # noqa: BLE001 — a broken image just falls back to the name
        return None
    w, h = im.size
    s = min(w, h)  # centre crop to a square, like object-fit: cover
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    return im.resize((size, size), Image.LANCZOS)


def _rounded(img: Image.Image, r: int) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.size[0] - 1, img.size[1] - 1], r, fill=255)
    out = Image.new("RGBA", img.size)
    out.paste(img, (0, 0), mask)
    return out


def render_png(board: dict, games: dict, fetch: Callable[[str], bytes | None] | None = None,
               dark: bool = False) -> bytes:
    """The board as PNG bytes, drawn like the board in the app (DESIGN.md, Tier Board):
    ruled rows, the tier's colour behind its name, covers with their names and play
    counts on a ledger-tint lane. ``dark`` uses the app's dark colours.
    ``games`` as for the board (id string → {"n", "t", "p", …})."""
    th = THEMES[bool(dark)]
    k = SCALE

    def px(v):
        return round(v * k)

    def g(i):
        return games.get(str(i)) or games.get(i) or {}

    urls = {i: g(i).get("t") for t in board["tiers"] for i in t["items"] if g(i).get("t")}
    covers: dict = {}
    if fetch and urls:
        with ThreadPoolExecutor(max_workers=8) as ex:
            for i, data in zip(urls, ex.map(fetch, urls.values())):
                covers[i] = _cover(data, px(COVER))

    title_f = _font(True, px(1.35 * BASE))
    label_f = _font(True, px(1.15 * BASE))
    name_f = _font(False, px(NAME_SIZE))
    fall_f = _font(True, px(0.85 * BASE))
    badge_f = _font(True, px(0.85 * BASE))
    credit_f = _font(False, px(BASE))
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))

    inner = WIDTH - 2 * MARGIN - 4                     # inside the 2px outer rule
    lane_w = inner - LABEL_W - 2
    per_row = max(1, (lane_w - 2 * PAD + GAP) // (COVER + GAP))
    rows = []
    for t in board["tiers"]:
        lines = max(1, -(-len(t["items"]) // per_row))
        rows.append(max(ROW_MIN, 2 * PAD + lines * CARD_H + (lines - 1) * GAP))
    title = board.get("title") or ""
    top = MARGIN + (round(1.35 * BASE * 1.2) + 14 if title else 0)
    box_h = sum(rows) + 2 * (len(rows) + 1)
    height = top + box_h + 24 + round(BASE * 1.4) + MARGIN

    img = Image.new("RGB", (px(WIDTH), px(height)), th["paper"])
    d = ImageDraw.Draw(img)
    if title:
        d.text((px(MARGIN), px(MARGIN)), _wrap(probe, title, title_f, px(WIDTH - 2 * MARGIN), 1)[0],
               font=title_f, fill=th["ink"])

    x0, x1 = MARGIN, WIDTH - MARGIN
    y = top + 2
    for t, h in zip(board["tiers"], rows):
        # label cell: the tier's colour, its name in ink or paper (whichever reads)
        d.rectangle([px(x0 + 2), px(y), px(x0 + 2 + LABEL_W) - 1, px(y + h) - 1], fill=t["color"])
        lines = _wrap(probe, t["name"] or " ", label_f, px(LABEL_W - 14), 4)
        lh = px(1.15 * BASE * 1.2)
        ly = px(y) + (px(h) - lh * len(lines)) // 2
        for n, line in enumerate(lines):
            lw = d.textlength(line, font=label_f)
            d.text((px(x0 + 2) + (px(LABEL_W) - lw) / 2, ly + n * lh), line, font=label_f,
                   fill=tl.label_ink(t["color"]))
        lx = x0 + 2 + LABEL_W + 2
        d.rectangle([px(lx), px(y), px(x1 - 2) - 1, px(y + h) - 1], fill=th["lane"])
        for n, i in enumerate(t["items"]):
            cx = lx + PAD + (n % per_row) * (COVER + GAP)
            cy = y + PAD + (n // per_row) * (CARD_H + GAP)
            info = g(i)
            im = covers.get(i)
            if im is not None:
                img.paste(_rounded(im, px(3)), (px(cx), px(cy)), _rounded(im, px(3)))
            else:
                d.rounded_rectangle([px(cx), px(cy), px(cx + COVER) - 1, px(cy + COVER) - 1], px(3), fill=th["empty"])
                label = info.get("n") or f"Game {i}"
                size = 0.85
                for size in (0.85, 0.78, 0.72):  # a long single word steps down rather than break
                    ff = _font(True, px(size * BASE))
                    if max(d.textlength(w, font=ff) for w in label.split() or [" "]) <= px(COVER - 8):
                        break
                fall_f = _font(True, px(size * BASE))
                nl = _wrap(probe, label, fall_f, px(COVER - 8), 4)
                flh = px(size * BASE * 1.15)
                ny = px(cy) + (px(COVER) - flh * len(nl)) // 2
                for m, line in enumerate(nl):
                    d.text((px(cx) + (px(COVER) - d.textlength(line, font=fall_f)) / 2, ny + m * flh), line,
                           font=fall_f, fill=th["ink"])
            d.rounded_rectangle([px(cx), px(cy), px(cx + COVER) - 1, px(cy + COVER) - 1], px(3),
                                outline=th["hair"], width=px(1))
            plays = int(info.get("p") or 0)
            if plays:  # the play-count pill, bottom right of the cover
                txt = str(plays)
                bw = max(px(1.6 * BASE), d.textlength(txt, font=badge_f) + px(0.7 * BASE))
                bh = px(1.35 * BASE)
                bx, by = px(cx + COVER - 3) - bw, px(cy + 64)
                d.rounded_rectangle([bx, by, bx + bw, by + bh], bh // 2, fill=th["paper"], outline=th["hair"], width=px(1))
                d.text((bx + bw / 2, by + bh / 2), txt, font=badge_f, fill=th["ink"], anchor="mm")
            for m, line in enumerate(_wrap(probe, info.get("n") or f"Game {i}", name_f, px(COVER), 2)):
                d.text((px(cx), px(cy + COVER + 2) + m * px(NAME_LH)), line, font=name_f, fill=th["ink"])
        y += h
        if y < top + box_h - 2:
            d.rectangle([px(x0), px(y), px(x1) - 1, px(y + 2) - 1], fill=th["rule"])
        y += 2
    # label column rule and the outer 2px box with 4px corners
    d.rectangle([px(x0 + 2 + LABEL_W), px(top), px(x0 + 2 + LABEL_W + 2) - 1, px(top + box_h) - 1], fill=th["rule"])
    d.rounded_rectangle([px(x0), px(top), px(x1) - 1, px(top + box_h) - 1], px(4), outline=th["rule"], width=px(2))
    d.text((px(MARGIN), px(top + box_h + 18)), CREDIT, font=credit_f, fill=th["pencil"])
    out = io.BytesIO()
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()
