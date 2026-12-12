"""Tier list (Tiers tab): sources, filters, board state, share links and text exports.

Pure pandas / stdlib, no Streamlit, so everything here is tested in
tests/test_tierlist.py. The board itself is drawn by tier_board.py and the PNG
by tier_png.py. Rules: CHALLENGES.md § Tier list.

Board state (what the board component sends back and what a share link holds)::

    {"title": str,
     "tiers": [{"name": "S", "color": "#ff7f7f", "items": [objectid, ...]}, ...],
     "pool": [objectid, ...],
     "removed": [objectid, ...]}   # taken off the list with ×; Reset puts them back
"""
from __future__ import annotations

import base64
import json
import re
import zlib

import pandas as pd

# ── Sources ────────────────────────────────────────────────────────────────────
SRC_COLLECTION = "All games in my collection"
SRC_OWNED = "Games I own"
SRC_PLAYED = "All games I've played"
SRC_FIRST = "Games first played in a date range"
SRC_TOP = "BGG Top N"
SRC_YEAR = "Games by year published"
SOURCES = [SRC_COLLECTION, SRC_OWNED, SRC_PLAYED, SRC_FIRST, SRC_TOP, SRC_YEAR]
# Sources built from the user's own data (they need a username and take the options)
USER_SOURCES = [SRC_COLLECTION, SRC_OWNED, SRC_PLAYED, SRC_FIRST]
TOP_SIZES = [20, 50, 100]

# Classic tier-list colours: light fills, so the label is ink on both grounds.
DEFAULT_TIERS = [
    ("S", "#ff7f7f"), ("A", "#ffbf7f"), ("B", "#ffdf7f"),
    ("C", "#ffff7f"), ("D", "#bfff7f"), ("F", "#7fbfff"),
]

POOL_COLUMNS = ["objectid", "name", "thumbnail", "year_int", "rank", "own", "in_collection",
                "is_expansion", "plays", "first_play", "last_play", "designers"]


def default_board(ids=(), title: str = "") -> dict:
    """A board with the six classic tiers, empty, and ``ids`` in the pool."""
    return {"title": title,
            "tiers": [{"name": n, "color": c, "items": []} for n, c in DEFAULT_TIERS],
            "pool": [int(i) for i in ids], "removed": []}


def play_stats(plays: pd.DataFrame | None) -> pd.DataFrame:
    """Per game, from *all* logged plays: ``plays`` (count), ``first_play``, ``last_play``.
    Incomplete plays count (they are logged plays)."""
    cols = ["plays", "first_play", "last_play"]
    if plays is None or plays.empty:
        return pd.DataFrame(columns=cols, index=pd.Index([], name="objectid"))
    p = plays.assign(date=pd.to_datetime(plays["date"]).dt.normalize(),
                     objectid=plays["objectid"].astype(int))
    g = p.groupby("objectid")["date"]
    return pd.DataFrame({"plays": g.size(), "first_play": g.min(), "last_play": g.max()})


def first_played_between(plays: pd.DataFrame | None, start, end) -> set[int]:
    """Ids of games whose first logged play *of all time* falls between ``start``
    and ``end`` (both days included). A game first played before ``start`` and
    replayed inside the range is not in."""
    stats = play_stats(plays)
    if stats.empty:
        return set()
    s = pd.Timestamp(start).normalize() if start is not None else None
    e = pd.Timestamp(end).normalize() if end is not None else None
    first = stats["first_play"]
    mask = pd.Series(True, index=first.index)
    if s is not None:
        mask &= first >= s
    if e is not None:
        mask &= first <= e
    return {int(i) for i in first.index[mask]}


def _per_game(details: pd.DataFrame | None) -> pd.DataFrame:
    if details is None or details.empty:
        return pd.DataFrame()
    return details.drop_duplicates("objectid").set_index("objectid")


def game_pool(collection: pd.DataFrame | None, expansions: pd.DataFrame | None,
              plays: pd.DataFrame | None, details: pd.DataFrame | None) -> pd.DataFrame:
    """Every game the user's sources can pick from, one row per game (``POOL_COLUMNS``).

    The collection's base games and expansions, plus played games outside the
    collection. Name, year, rank, thumbnail and designers come from ``/thing``
    (``details``) when it has them, else from the collection, else (name only)
    from the plays. Play counts and first / last play are from all logged plays.
    """
    parts = []
    for df, is_exp in ((collection, False), (expansions, True)):
        if df is not None and not df.empty:
            part = pd.DataFrame({
                "objectid": df["objectid"].astype(int).values,
                "name": df["name"].values,
                "thumbnail": df["thumbnail"].values if "thumbnail" in df else "",
                "year_int": pd.to_numeric(df["year_int"] if "year_int" in df else df.get("year"),
                                          errors="coerce").values,
                "rank": pd.to_numeric(df["rank"], errors="coerce").values if "rank" in df else None,
                "own": df["own"].astype(bool).values if "own" in df else False,
                "in_collection": True,
                "is_expansion": is_exp,
            })
            parts.append(part)
    known = set()
    for part in parts:
        known |= set(part["objectid"])
    stats = play_stats(plays)
    extra = [int(i) for i in stats.index if int(i) not in known]
    if extra:
        names = (plays.assign(objectid=plays["objectid"].astype(int)).groupby("objectid")["game_name"].first()
                 if plays is not None and "game_name" in plays else pd.Series(dtype=object))
        exp_ids = (set(plays.loc[plays["is_expansion"].astype(bool), "objectid"].astype(int))
                   if plays is not None and "is_expansion" in plays else set())
        parts.append(pd.DataFrame({
            "objectid": extra, "name": [names.get(i, "") for i in extra], "thumbnail": "",
            "year_int": float("nan"), "rank": None, "own": False, "in_collection": False,
            "is_expansion": [i in exp_ids for i in extra],
        }))
    if not parts:
        return pd.DataFrame(columns=POOL_COLUMNS)
    out = pd.concat(parts, ignore_index=True).drop_duplicates("objectid", keep="first")

    thing = _per_game(details)
    if not thing.empty:
        ids = out["objectid"]
        for col, dst in (("name", "name"), ("thumbnail", "thumbnail"), ("year_int", "year_int"), ("rank", "rank")):
            if col in thing:
                new = ids.map(thing[col].to_dict())
                ok = new.notna() & (new.astype(str) != "")
                out[dst] = out[dst].astype(object).where(~ok, new)
        if "type" in thing:  # /thing knows best whether a played game is an expansion
            typ = ids.map(thing["type"].to_dict())
            out["is_expansion"] = out["is_expansion"].where(typ.isna(), typ == "boardgameexpansion")
        des = ids.map(thing["designers"].to_dict()) if "designers" in thing else pd.Series([None] * len(out))
        out["designers"] = [tuple(d) if isinstance(d, (tuple, list)) else () for d in des]
    else:
        out["designers"] = [()] * len(out)
    out["year_int"] = pd.to_numeric(out["year_int"], errors="coerce")
    out["rank"] = pd.to_numeric(out["rank"], errors="coerce").astype("Int64")
    out["thumbnail"] = out["thumbnail"].fillna("").astype(str)
    out["name"] = out["name"].fillna("").astype(str)
    out["plays"] = out["objectid"].map(stats["plays"].to_dict()).fillna(0).astype(int)
    out["first_play"] = pd.to_datetime(out["objectid"].map(stats["first_play"].to_dict()))
    out["last_play"] = pd.to_datetime(out["objectid"].map(stats["last_play"].to_dict()))
    out["is_expansion"] = out["is_expansion"].astype(bool)
    out["own"] = out["own"].astype(bool)
    return out[POOL_COLUMNS].sort_values("name", key=lambda s: s.str.lower()).reset_index(drop=True)


def user_source(pool: pd.DataFrame, source: str, plays: pd.DataFrame | None = None,
                start=None, end=None) -> pd.DataFrame:
    """The rows of ``pool`` (``game_pool``) that one of the user's sources picks."""
    if pool is None or pool.empty:
        return pool
    if source == SRC_COLLECTION:
        return pool[pool["in_collection"]]
    if source == SRC_OWNED:
        return pool[pool["own"]]
    if source == SRC_PLAYED:
        return pool[pool["plays"] > 0]
    if source == SRC_FIRST:
        return pool[pool["objectid"].isin(first_played_between(plays, start, end))]
    raise ValueError(f"not a user source: {source}")


def filter_games(df: pd.DataFrame, include_expansions: bool = False, min_plays: int = 0,
                 years: tuple | None = None, designers=()) -> pd.DataFrame:
    """The options on the user's sources. ``years`` = (from, to), either may be None;
    a game with no known year is out once a year limit is set. ``designers``: keep a
    game when any of its designers is picked (empty = no designer filter)."""
    if df is None or df.empty:
        return df
    out = df
    if not include_expansions:
        out = out[~out["is_expansion"]]
    if min_plays:
        out = out[out["plays"] >= int(min_plays)]
    if years:
        lo, hi = years
        y = out["year_int"]
        if lo is not None:
            out = out[y.notna() & (y >= lo)]
            y = out["year_int"]
        if hi is not None:
            out = out[y.notna() & (y <= hi)]
    picked = set(designers or ())
    if picked:
        out = out[out["designers"].map(lambda ds: bool(picked & set(ds or ())))]
    return out


def designer_options(df: pd.DataFrame) -> list[str]:
    """Designers of the games in ``df``, most games first, then by name."""
    if df is None or df.empty or "designers" not in df:
        return []
    counts = pd.Series([d for ds in df["designers"] for d in (ds or ()) if d and d != "(Uncredited)"])
    if counts.empty:
        return []
    vc = counts.value_counts()
    return sorted(vc.index, key=lambda d: (-vc[d], d.lower()))


# ── Rank snapshot sources (data/ranks/monthly/*.csv: ID, Rank, Name, Year) ─────
def read_ranks_table(path_or_buffer) -> pd.DataFrame:
    """A monthly rank snapshot as ``objectid, rank, name, year_int`` sorted by rank."""
    df = pd.read_csv(path_or_buffer, dtype={"ID": "int64", "Rank": "int64", "Name": str},
                     keep_default_na=False)
    out = pd.DataFrame({
        "objectid": df["ID"].astype("int64"), "rank": df["Rank"].astype("int64"),
        "name": df["Name"] if "Name" in df else "",
        "year_int": pd.to_numeric(df["Year"], errors="coerce") if "Year" in df else float("nan"),
    })
    return out.sort_values(["rank", "objectid"]).reset_index(drop=True)


def top_n(ranks: pd.DataFrame, n: int) -> pd.DataFrame:
    """The ``n`` best-ranked games."""
    return ranks.nsmallest(int(n), "rank") if ranks is not None else ranks


def by_year(ranks: pd.DataFrame, first: int, last: int | None = None, n: int = 50) -> pd.DataFrame:
    """The ``n`` best-ranked games published from ``first`` to ``last`` (one year when
    ``last`` is None). Unranked games aren't in a snapshot, so they never show up."""
    last = first if last is None else last
    lo, hi = min(first, last), max(first, last)
    y = ranks["year_int"]
    return ranks[y.notna() & (y >= lo) & (y <= hi)].nsmallest(int(n), "rank")


# ── Board state ────────────────────────────────────────────────────────────────
MAX_TIERS = 20
MAX_NAME = 40
MAX_TITLE = 80
MAX_GAMES = 1000
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def clean_board(state) -> dict:
    """``state`` as a valid board: known keys only, ids as ints, each id in one
    place only (first wins), names and colours checked. Raises ValueError when
    it isn't a board at all."""
    if not isinstance(state, dict) or not isinstance(state.get("tiers"), list):
        raise ValueError("not a tier list")
    seen: set[int] = set()

    def ids(seq):
        out = []
        for i in seq if isinstance(seq, list) else []:
            try:
                i = int(i)
            except (TypeError, ValueError):
                continue
            if i > 0 and i not in seen and len(seen) < MAX_GAMES:
                seen.add(i)
                out.append(i)
        return out

    tiers = []
    for t in state["tiers"][:MAX_TIERS]:
        if not isinstance(t, dict):
            continue
        color = str(t.get("color", ""))
        tiers.append({"name": str(t.get("name", ""))[:MAX_NAME],
                      "color": color.lower() if _HEX.match(color) else "#d3d9e1",
                      "items": ids(t.get("items"))})
    return {"title": str(state.get("title", "") or "")[:MAX_TITLE], "tiers": tiers,
            "pool": ids(state.get("pool")), "removed": ids(state.get("removed"))}


def placed_ids(state: dict) -> list[int]:
    return [i for t in state["tiers"] for i in t["items"]]


def merge_board(state: dict | None, ids, title: str | None = None) -> dict:
    """Refresh a board with the source's current ``ids``: every game still in the
    source keeps its tier and position (a game taken off the list stays off), new
    games go to the end of the pool, and games no longer in the source are
    dropped. ``state=None`` → a fresh board."""
    ids = [int(i) for i in ids]
    if not state:
        return default_board(ids, title or "")
    state = clean_board(state)
    keep = set(ids)
    for t in state["tiers"]:
        t["items"] = [i for i in t["items"] if i in keep]
    state["pool"] = [i for i in state["pool"] if i in keep]
    state["removed"] = [i for i in state["removed"] if i in keep]
    have = set(placed_ids(state)) | set(state["pool"]) | set(state["removed"])
    state["pool"] += [i for i in ids if i not in have]
    if title is not None and not state["title"]:
        state["title"] = title
    return state


# ── Share links: JSON → zlib → base64url, in ?tl= ─────────────────────────────
SHARE_VERSION = 1


def encode_share(state: dict) -> str:
    """A compact, URL-safe string for a board (the pool is left out: a shared list
    shows only what was placed)."""
    st_ = clean_board(state)
    data = {"v": SHARE_VERSION, "t": st_["title"],
            "r": [[t["name"], t["color"][1:], t["items"]] for t in st_["tiers"]]}
    raw = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode("ascii").rstrip("=")


def decode_share(code: str) -> dict:
    """The board in a share string (``encode_share``). Raises ValueError for a
    damaged or foreign link."""
    try:
        code = (code or "").strip()
        d = zlib.decompressobj()
        raw = d.decompress(base64.urlsafe_b64decode(code + "=" * (-len(code) % 4)), 200_000)
        if not d.eof:  # cut short (or too big): the checksum at the end is missing
            raise ValueError("incomplete")
        data = json.loads(raw.decode("utf-8"))
        tiers = [{"name": n, "color": f"#{c}", "items": items} for n, c, items in data["r"]]
    except Exception as e:  # noqa: BLE001 — any damage means "not a valid link"
        raise ValueError("This tier list link is damaged or incomplete.") from e
    if data.get("v") != SHARE_VERSION:
        raise ValueError("This tier list link was made by a newer version of BGG Tools.")
    return clean_board({"title": data.get("t", ""), "tiers": tiers, "pool": [], "removed": []})


# ── Text exports ───────────────────────────────────────────────────────────────
def _name(names: dict, i: int) -> str:
    return str(names.get(i) or names.get(str(i)) or f"Game {i}")


def board_text(state: dict, names: dict) -> str:
    """Plain text: optional title, then one line per tier, ``S: Ra, Azul``."""
    lines = [state["title"]] if state.get("title") else []
    for t in state["tiers"]:
        lines.append(f"{t['name']}: " + ", ".join(_name(names, i) for i in t["items"]))
    return "\n".join(lines)


def board_bbcode(state: dict, names: dict, links: bool = True) -> str:
    """A BGG forum post: a bold title, then per tier its name on the tier colour
    and its games (``[thing=ID][/thing]`` links, or plain names)."""
    out = [f"[b]{state['title']}[/b]", ""] if state.get("title") else []
    for t in state["tiers"]:
        games = [f"[thing={i}][/thing]" if links else _name(names, i) for i in t["items"]]
        out.append(f"[b][bgcolor={t['color']}][color=#20242c] {t['name']} [/color][/bgcolor][/b] "
                   + (", ".join(games) if games else "[i]none[/i]"))
    return "\n".join(out)


def label_ink(color: str) -> str:
    """Ink (#20242c) or paper (#ffffff) for a tier label, whichever contrasts more."""
    def lum(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    try:
        r, g, b = (int(color[k:k + 2], 16) for k in (1, 3, 5))
    except (ValueError, TypeError):
        return "#20242c"
    L = 0.2126 * lum(r) + 0.7152 * lum(g) + 0.0722 * lum(b)
    ink = 0.2126 * lum(0x20) + 0.7152 * lum(0x24) + 0.0722 * lum(0x2c)
    return "#20242c" if (L + 0.05) / (ink + 0.05) >= 1.05 / (L + 0.05) else "#ffffff"
