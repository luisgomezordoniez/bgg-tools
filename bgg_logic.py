"""Plain calculation helpers for BGG Tools.

Nothing in here imports Streamlit, so every function can be unit-tested with
plain pandas DataFrames (see tests/test_bgg_logic.py).

Data shapes used throughout:

* ``plays`` – one row per individual play (``fetch_plays`` already expands
  ``quantity``), with at least ``date`` (datetime64), ``objectid`` (int) and
  optionally ``game_name`` and ``incomplete`` (bool).
* ``coll``  – the collection DataFrame from ``fetch_collection``.
"""
from __future__ import annotations

import math

import pandas as pd


# ── Dates ──────────────────────────────────────────────────────────────────────
def _day(value) -> pd.Timestamp | None:
    """Turn a date / datetime / string into a midnight Timestamp (None stays None)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    ts = pd.Timestamp(value)
    if pd.isna(ts):
        return None
    return ts.normalize()


def _complete_only(plays: pd.DataFrame, include_incomplete: bool) -> pd.DataFrame:
    if include_incomplete or "incomplete" not in plays.columns:
        return plays
    return plays[~plays["incomplete"].fillna(False).astype(bool)]


# ── Safe lookups by objectid ───────────────────────────────────────────────────
def map_ids(keys: pd.Series, mapper, default=None) -> pd.Series:
    """``keys.map(mapper)`` that also works when ``mapper`` is empty.

    ``Series.map`` with an empty Series casts the mapper to float64, and pandas 3
    refuses to cast an empty datetime Series to float ("Cannot cast DatetimeArray
    to dtype float64"). Looking values up in a plain dict avoids that.
    Missing keys get ``default``; the result is object dtype, so callers convert
    it: ``.astype("int64")`` for counts, ``pd.to_datetime(...)`` for dates.
    """
    lookup = mapper.to_dict() if isinstance(mapper, pd.Series) else dict(mapper or {})
    return pd.Series([lookup.get(k, default) for k in keys], index=keys.index, dtype=object)


def map_counts(keys: pd.Series, counts) -> pd.Series:
    """Play count for each key (0 when missing), as int64."""
    return map_ids(keys, counts, 0).astype("int64")


def map_dates(keys: pd.Series, dates) -> pd.Series:
    """Date for each key (NaT when missing), as datetime64."""
    out = map_ids(keys, dates, None)
    return pd.to_datetime(out) if len(out) else pd.Series(index=keys.index, dtype="datetime64[ns]")


NO_VARIETY = "Not enough rating variety to compare"


def safe_corr(a: pd.Series, b: pd.Series) -> float | None:
    """Pearson's r of two paired series, or None when it isn't defined: fewer than
    two pairs, or one side the same everywhere (e.g. every shared game rated 8)."""
    a, b = pd.to_numeric(a, errors="coerce"), pd.to_numeric(b, errors="coerce")
    ok = a.notna() & b.notna()
    a, b = a[ok], b[ok]
    if len(a) < 2 or a.nunique() < 2 or b.nunique() < 2:
        return None
    r = float(a.reset_index(drop=True).corr(b.reset_index(drop=True)))
    return r if math.isfinite(r) else None


def taste_label(r: float | None) -> tuple[str, str]:
    """Compatibility's taste label for rating correlation ``r`` and its INK colour key.

    Thresholds calibrated on 297 real BGG user pairs: median r = 0.16, p90 = 0.35,
    max observed = 0.59. An undefined r (None or NaN) gets no taste label."""
    if r is None or not math.isfinite(r): return NO_VARIETY,              "subtext"
    if r < 0.00:                        return "🔴 Very different taste", "bad"
    if r < 0.15:                        return "🟠 Little overlap",       "warn"
    if r < 0.30:                        return "🟡 Some common taste",    "text"
    if r < 0.45:                        return "🟢 Similar taste",        "good"
    return                                     "🌟 Very similar taste",   "good"


def top_per_group(df: pd.DataFrame, by: str, col: str, n: int, largest: bool = False) -> pd.DataFrame:
    """The ``n`` rows with the smallest (or ``largest``) ``col`` in each ``by`` group,
    every column kept, groups in order. Like ``groupby(by).apply(lambda g: g.nsmallest(n, col))``
    (rows without a value skipped, the first of equal values kept), which pandas 3 no
    longer allows: its result drops the ``by`` column (Mechanics Explorer's KeyError)."""
    d = df.dropna(subset=[col]).sort_values([by, col], ascending=[True, not largest], kind="stable")
    return d.groupby(by, sort=False).head(int(n))


# ── T06: period / point-in-time helpers ───────────────────────────────────────
def plays_in_period(
    plays: pd.DataFrame,
    start=None,
    end=None,
    include_incomplete: bool = True,
) -> pd.DataFrame:
    """Return the plays dated between ``start`` and ``end``, both days included.

    ``start=None`` means "from the first play", ``end=None`` means "up to the
    last play". Plays logged as incomplete are dropped when
    ``include_incomplete`` is False.
    """
    if plays is None or plays.empty:
        return plays.copy() if plays is not None else pd.DataFrame(columns=["date", "objectid"])
    out = _complete_only(plays, include_incomplete)
    dates = pd.to_datetime(out["date"]).dt.normalize()
    s, e = _day(start), _day(end)
    mask = pd.Series(True, index=out.index)
    if s is not None:
        mask &= dates >= s
    if e is not None:
        mask &= dates <= e
    return out[mask].copy()


def counts_in_period(
    plays: pd.DataFrame,
    start=None,
    end=None,
    include_incomplete: bool = True,
) -> pd.Series:
    """Number of plays per ``objectid`` between ``start`` and ``end`` (inclusive)."""
    sel = plays_in_period(plays, start, end, include_incomplete)
    if sel is None or sel.empty:
        return pd.Series(dtype="int64", name="plays")
    return sel.groupby("objectid").size().astype("int64").rename("plays")


def counts_at(
    plays: pd.DataFrame,
    as_of=None,
    include_incomplete: bool = True,
) -> pd.Series:
    """Lifetime play count per ``objectid`` on ``as_of`` (plays on that day included).

    ``as_of=None`` means "today / all plays". For "plays before the challenge
    started" use ``counts_at(plays, start - 1 day)``.
    Games with no plays are simply absent; use ``.reindex(ids, fill_value=0)``
    to get zeros.
    """
    return counts_in_period(plays, None, as_of, include_incomplete)


# ── T08: game scope ────────────────────────────────────────────────────────────
SCOPE_OWNED = "Owned only"
SCOPE_COLLECTION = "All in collection"
SCOPE_PLAYED = "All played games"
SCOPE_RATED = "All rated games"
SCOPES = [SCOPE_OWNED, SCOPE_COLLECTION, SCOPE_PLAYED, SCOPE_RATED]


def games_in_scope(coll: pd.DataFrame, plays: pd.DataFrame | None, scope: str,
                   extra: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return the games (``objectid``, ``name``) that a challenge should look at.

    * Owned only        – collection rows with ``own`` True.
    * All in collection – every collection row (owned, previously owned, rated,
                          played, …; whatever ``fetch_collection`` kept).
    * All played games  – every game with at least one logged play, *including*
                          games that aren't in the collection (name from the play).
    * All rated games   – collection rows with a user rating.

    Extra collection columns (rank, year, …) are kept when the game is in the
    collection, so callers can still use them.

    ``extra`` (T20) holds rows for played games that aren't in the collection
    (``played_extra_games``, owned expansions…) with the same columns. With
    *All played games* it fills their rank, year, etc.; collection rows win
    when an id is in both. The other scopes ignore it.
    """
    if scope not in SCOPES:
        raise ValueError(f"Unknown scope: {scope!r}")
    coll = coll if coll is not None else pd.DataFrame(columns=["objectid", "name"])

    if scope == SCOPE_OWNED:
        out = coll[coll["own"].fillna(False).astype(bool)] if "own" in coll else coll.iloc[0:0]
    elif scope == SCOPE_COLLECTION:
        out = coll
    elif scope == SCOPE_RATED:
        out = coll[coll["rating"].notna()] if "rating" in coll else coll.iloc[0:0]
    else:  # played
        if plays is None or plays.empty:
            return coll.iloc[0:0].copy()
        played = (
            plays.groupby("objectid", as_index=False)
            .agg(game_name=("game_name", "first") if "game_name" in plays else ("objectid", "first"))
        )
        known = coll
        if extra is not None and not extra.empty:
            known = pd.concat([coll, extra], ignore_index=True).drop_duplicates("objectid")
        out = played.merge(known, on="objectid", how="left")
        if "name" not in out:
            out["name"] = None
        out["name"] = out["name"].where(out["name"].notna() & (out["name"] != ""), out["game_name"])
        out = out.drop(columns=["game_name"])
    return out.drop_duplicates("objectid").reset_index(drop=True).copy()


def apply_exclusions(games: pd.DataFrame, excluded_ids) -> pd.DataFrame:
    """Drop games whose ``objectid`` is in ``excluded_ids`` (DST, pardoned, …)."""
    if not excluded_ids:
        return games
    return games[~games["objectid"].isin(set(excluded_ids))].copy()


# ── T09: play-count filter ─────────────────────────────────────────────────────
def filter_by_play_count(
    games: pd.DataFrame,
    lifetime_counts: pd.Series,
    min_plays: int | None = 0,
    max_plays: int | None = None,
    include_unplayed: bool = True,
) -> pd.DataFrame:
    """Keep games whose lifetime play count is within ``[min_plays, max_plays]``.

    * ``lifetime_counts`` maps ``objectid`` → plays (e.g. ``counts_at(plays)``);
      games missing from it have 0 plays.
    * ``max_plays=None`` means no upper limit.
    * Unplayed games (0 plays) are kept only when ``include_unplayed`` is True
      and ``min_plays`` is 0: a minimum of 1+ leaves them out (Min lifetime
      plays = 1 means "games I've played"). They're dropped when it's False even
      if ``min_plays`` is 0.

    Returns a copy of ``games`` with a ``lifetime_plays`` column added.
    """
    out = games.copy()
    counts = lifetime_counts if lifetime_counts is not None else pd.Series(dtype="int64")
    out["lifetime_plays"] = map_counts(out["objectid"], counts)
    lo = int(min_plays or 0)
    played = out["lifetime_plays"] > 0
    keep = played & (out["lifetime_plays"] >= lo)
    if max_plays is not None:
        keep &= out["lifetime_plays"] <= int(max_plays)
    if include_unplayed and lo == 0:
        keep |= ~played
    return out[keep].copy()


# ── Play-history guard ─────────────────────────────────────────────────────────
NO_PLAYS_MESSAGE = "No plays logged on BGG for this user."
NOT_LOADED_MESSAGE = "Click **🎲 Load everything** in the sidebar first."


def plays_problem(all_plays: pd.DataFrame | None, error: str | None = None):
    """Why a play-based tool can't run yet, as ``(level, message)``; None when it can.

    * play history failed to load      → ("warning", "...try again")
    * nothing loaded yet               → ("warning", NOT_LOADED_MESSAGE)
    * loaded, but the user has 0 plays → ("info", NO_PLAYS_MESSAGE)
    """
    if error:
        return ("warning", f"⚠️ Play history didn't load: {error} "
                           "Click **🎲 Load everything** to try again.")
    if all_plays is None:
        return ("warning", NOT_LOADED_MESSAGE)
    if all_plays.empty:
        return ("info", NO_PLAYS_MESSAGE)
    return None


# ── Milestones reached in a period (T11 Five and Dime, reused by Deep Dive) ────
def nth_play_dates(plays: pd.DataFrame, n: int, include_incomplete: bool = True) -> pd.Series:
    """Date of each game's ``n``-th lifetime play (``objectid`` → Timestamp).

    Games with fewer than ``n`` plays are absent. Plays on the same day keep
    their order, so ties on a date don't matter: the date is the same.
    """
    if plays is None or plays.empty or n < 1:
        return pd.Series(dtype="datetime64[ns]", name="date")
    p = _complete_only(plays, include_incomplete)
    p = p.assign(_d=pd.to_datetime(p["date"]).dt.normalize()).sort_values("_d", kind="stable")
    rank = p.groupby("objectid").cumcount() + 1
    hit = p[rank == n]
    return hit.set_index("objectid")["_d"].rename("date")


def milestones_in_period(
    plays: pd.DataFrame,
    ids,
    start=None,
    end=None,
    targets=(5, 10),
    include_incomplete: bool = True,
) -> pd.DataFrame:
    """Which lifetime play-count targets each game reached between ``start`` and ``end``.

    For every game in ``ids``:
    * ``plays_before`` (B) = lifetime plays up to the day before ``start``
      (0 when ``start`` is None),
    * ``plays_at_end`` (E) = lifetime plays up to ``end`` (both days included),
    * ``reached_<t>`` is True when ``B < t <= E`` (a game already at ``t`` before
      the start doesn't count again), and ``date_<t>`` is the date of its t-th
      lifetime play (NaT when not reached in the period),
    * ``next_target`` = the smallest target still above E (None when all are
      reached) and ``to_go`` = ``next_target - E``.
    """
    ids = list(dict.fromkeys(int(i) for i in ids))
    targets = sorted({int(t) for t in targets})
    s = _day(start)
    before = (
        counts_at(plays, s - pd.Timedelta(days=1), include_incomplete)
        if s is not None and plays is not None and not plays.empty
        else pd.Series(dtype="int64")
    )
    at_end = (
        counts_at(plays, end, include_incomplete)
        if plays is not None and not plays.empty
        else pd.Series(dtype="int64")
    )
    out = pd.DataFrame({"objectid": ids})
    out["plays_before"] = map_counts(out["objectid"], before)
    out["plays_at_end"] = map_counts(out["objectid"], at_end)
    B, E = out["plays_before"], out["plays_at_end"]
    for t in targets:
        out[f"reached_{t}"] = (B < t) & (E >= t)
        dates = map_dates(out["objectid"], nth_play_dates(plays, t, include_incomplete))
        out[f"date_{t}"] = dates.where(out[f"reached_{t}"])
    nxt = pd.Series([None] * len(out), index=out.index, dtype="object")
    for t in reversed(targets):
        nxt = nxt.where(~(E < t), t)
    out["next_target"] = pd.array(nxt, dtype="Int64")
    out["to_go"] = (out["next_target"] - E).astype("Int64")
    return out


def closest_to_targets(milestones: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """The ``n`` games closest to their next target (smallest ``to_go``), most plays first on ties."""
    left = milestones[milestones["next_target"].notna()]
    return left.sort_values(["to_go", "plays_at_end", "objectid"], ascending=[True, False, True]).head(n)



# ── T12: Five and Dime levels ─────────────────────────────────────────────────
FD_OBSESSED = "Obsessed"
FD_CUSTOM = "Custom"
# level → (games needed, "or" / "and"): "or" = that many games to 5 OR to 10 plays,
# "and" = that many games to 5 AND that many to 10.
FIVE_AND_DIME_LEVELS = {
    "Easy":    (5, "or"),
    "Normal":  (5, "and"),
    "Hard":    (10, "or"),
    "Extreme": (10, "and"),
}


def five_and_dime_goal(
    level: str,
    n5: int,
    n10: int,
    custom_count: int | None = None,
    custom_mode: str = "or",
    all_played: tuple[int, int] | None = None,
) -> dict:
    """Is a Five and Dime level met?

    * ``n5`` / ``n10`` = games that reached 5 / 10 plays (however the tab counts them).
    * Easy … Extreme use FIVE_AND_DIME_LEVELS.
    * ``Custom``: ``custom_count`` games, with ``custom_mode`` "or" / "and".
    * ``Obsessed``: ``custom_count`` games to 5, or, when ``all_played=(at_5, played)``
      is given, every played game in scope to 5 (``at_5`` of ``played`` are there).

    Returns ``{"goal": str, "done": bool, "need_5": int, "need_10": int}``; need_* is
    how many more games are still needed for that target (0 when it isn't required
    or is met; for "or" levels both show what's left on each side).
    """
    if level == FD_OBSESSED:
        if all_played is not None:
            at5, played = all_played
            need = max(0, int(played) - int(at5))
            return {"goal": f"All {played} played games to 5 plays", "done": need == 0,
                    "need_5": need, "need_10": 0}
        count = int(custom_count or 0)
        need = max(0, count - int(n5))
        return {"goal": f"{count} games to 5 plays", "done": need == 0, "need_5": need, "need_10": 0}
    if level == FD_CUSTOM:
        count, mode = int(custom_count or 0), custom_mode
    elif level in FIVE_AND_DIME_LEVELS:
        count, mode = FIVE_AND_DIME_LEVELS[level]
    else:
        raise ValueError(f"Unknown Five and Dime level: {level!r}")
    need5, need10 = max(0, count - int(n5)), max(0, count - int(n10))
    if mode == "or":
        done = need5 == 0 or need10 == 0
        goal = f"{count} games to 5 plays or {count} games to 10 plays"
    elif mode == "and":
        done = need5 == 0 and need10 == 0
        goal = f"{count} games to 5 plays and {count} games to 10 plays"
    else:
        raise ValueError(f"Unknown mode: {mode!r}")
    return {"goal": goal, "done": done, "need_5": need5, "need_10": need10}


# ── BGG post export (BBCode microbadges) ──────────────────────────────────────
STAR = ":star:"      # done (emoji code)
NOSTAR = ":nostar:"  # still to do


def microbadge(badge_id) -> str:
    """One BGG microbadge tag: ``[microbadge=ID]``."""
    return f"[microbadge={int(badge_id)}]"


def badge(b) -> str:
    """A badge as BBCode: a number (or digits) is a microbadge id, anything else
    is used as it is (an emoji code such as ``:star:``)."""
    if isinstance(b, bool):
        raise TypeError("badge must be a microbadge id or an emoji code")
    if isinstance(b, int) or (isinstance(b, str) and b.strip().isdigit()):
        return microbadge(int(b))
    return str(b)


def badge_strip(parts, length: int | None = None, fill=None) -> str:
    """A row of badges separated by spaces.

    ``parts`` is ``[(badge, count), ...]`` in order; a badge is a microbadge id
    or an emoji code like ``:star:`` (see ``badge``). Negative counts count as 0.
    With ``length``, the strip is cut to at most ``length`` badges and, when
    ``fill`` is given, padded with ``fill`` badges up to ``length``.
    Reusable for any slot-style challenge post (Five and Dime, NxN, Staircase).
    """
    ids = []
    for badge_id, count in parts:
        ids += [badge_id] * max(0, int(count))
    if length is not None:
        ids = ids[: max(0, int(length))]
        if fill is not None:
            ids += [fill] * (int(length) - len(ids))
    return " ".join(badge(i) for i in ids)


FD_BADGES = {"before_period": 54120, "in_period": 54118, "new_game": 54126, "slot": 54116}
# Labels for the badge settings in the app
FD_BADGE_LEGEND = {
    "before_period": "Play before the period",
    "in_period": "Play in the period",
    "new_game": "New game in the period",
    "slot": "Slot to play",
}
FD_SECTION_NAMES = {5: "Fives", 10: "Dimes"}


def five_and_dime_level_count(level: str, custom_count: int | None = None,
                              played_total: int | None = None) -> int:
    """How many games a level asks for per target (the y in "Progress: x/y")."""
    if level in FIVE_AND_DIME_LEVELS:
        return FIVE_AND_DIME_LEVELS[level][0]
    if level == FD_OBSESSED and played_total is not None:
        return int(played_total)
    return int(custom_count or 0)


def five_and_dime_sections(milestones: pd.DataFrame, targets=(5, 10), level_count: int | None = None) -> dict:
    """Split games between the Fives and Dimes sections of the BGG post.

    S = plays before the period, E = lifetime plays at the end. **A game counts
    in one section only.**

    * Fives completed: S < 5 <= E, in the order they reached 5 (``date_5``).
    * Dimes completed: S < 10 <= E, in the order they reached 10 (``date_10``).
    * A game that went from under 5 to 10+ in the period could fill either.
      It goes to Dimes, unless Fives is short of ``level_count`` and Dimes has
      more than it needs; then the latest such games move back to Fives.
    * With both targets, Fives keeps only the first ``level_count`` games that
      reached 5. Later ones (still under 10) move up to the Dimes candidates.
    * Fives candidates: S < 5 and E < 5. Dimes candidates: S < 10, not at 10,
      that started at 5+ **or** reached 5+ by the end (like Sky Team in the
      2025 post), and aren't already listed under Fives.

    ``level_count`` None means no cap. Returns ``{target: {"completed": [index…],
    "candidates": [index…]}}`` for the selected targets (index labels of
    ``milestones``).
    """
    m = milestones
    S = m["plays_before"].astype(int)
    E = m["plays_at_end"].astype(int)
    tset = set(int(t) for t in targets)
    cap = None if level_count is None else int(level_count)

    def by_date(idx, col):
        return list(m.loc[list(idx)].assign(_d=lambda d: d[col])
                    .sort_values(["_d", "name"], kind="stable").index)

    def cands(mask):
        sel = m[mask].assign(_s=lambda d: d["plays_before"], _new=lambda d: d["plays_before"] != 0)
        return list(sel.sort_values(["_new", "_s", "name"], kind="stable").index)

    only5 = set(m.index[(S < 5) & (E >= 5) & (E < 10)])
    both = set(m.index[(S < 5) & (E >= 10)])
    dimes_only = set(m.index[(S >= 5) & (S < 10) & (E >= 10)])
    out = {}
    if 10 not in tset:
        fives = by_date(only5 | both, "date_5")
        out[5] = {"completed": fives, "candidates": cands((S < 5) & (E < 5))}
        return out
    if 5 not in tset:
        out[10] = {"completed": by_date(dimes_only | both, "date_10"),
                   "candidates": cands((S < 10) & (E < 10) & ((S >= 5) | (E >= 5)))}
        return out

    dimes = by_date(dimes_only | both, "date_10")
    fives = by_date(only5, "date_5")
    # Fives short and Dimes has spare games that also reached 5: move the latest back
    movable = [i for i in reversed(dimes) if i in both]
    while cap is not None and len(fives) < cap and len(dimes) > cap and movable:
        i = movable.pop(0)
        dimes.remove(i)
        fives.append(i)
    fives = by_date(fives, "date_5")
    if cap is not None and len(fives) > cap:
        fives = fives[:cap]  # the rest (still under 10) become Dimes candidates below
    in_fives = set(fives)
    dimes_cand = cands((S < 10) & (E < 10) & ((S >= 5) | (E >= 5)) & ~m.index.isin(list(in_fives)))
    out[5] = {"completed": fives, "candidates": cands((S < 5) & (E < 5))}
    out[10] = {"completed": dimes, "candidates": dimes_cand}
    return out


def build_five_and_dime_post(
    milestones: pd.DataFrame,
    level: str,
    targets=(5, 10),
    badges: dict | None = None,
    custom_count: int | None = None,
    custom_mode: str = "or",
    obsessed_all: bool = False,
    year: int | None = None,
    intro: str = "",
) -> str:
    """BGG geeklist / forum text (BBCode) for a Five and Dime entry.

    Matches docs/examples/five_and_dime_2025.txt. ``year`` (e.g. 2025) words the
    legend as "Plays from 2025." …; leave it None for a period that isn't one
    calendar year ("Plays in the period." …).

    ``milestones`` is ``milestones_in_period(...)`` for targets 5 and 10, with a
    ``name`` column added. For each game: S = plays before the period
    (``plays_before``) and P = plays in the period (``plays_at_end - plays_before``).

    * Which game goes in which section is decided by ``five_and_dime_sections``:
      each game is listed in one section only. Completed rows come first, in the
      order they reached the target, then a blank line, then the candidates
      (new games, S = 0, first, then S ascending, then name).
    * Row = badge strip of t badges (min(S, t) before-period, then
      min(P, t − that) in-period, the rest slots) + TAB + name + TAB + S, or the
      new-game badge when S = 0.
    * Header says whether the level is met (``five_and_dime_goal``); the legend
      lists the in-period, before-period and new-game badges (the slot badge has
      no legend line, as in the example).
    * ``intro`` (optional) goes under the header, where the example says "I will
      aim for the normal level."; when empty there's no intro line.
    """
    b = dict(FD_BADGES)
    b.update(badges or {})
    m = milestones.copy()
    S = m["plays_before"].astype(int)
    P = (m["plays_at_end"] - m["plays_before"]).astype(int)
    E = m["plays_at_end"].astype(int)
    targets = [t for t in (5, 10) if t in set(int(x) for x in targets)]

    played_total = int((E > 0).sum())
    at5 = int((E >= 5).sum())
    y = five_and_dime_level_count(level, custom_count, played_total if obsessed_all else None)
    sections = five_and_dime_sections(m, targets, y)
    goal = five_and_dime_goal(
        level, len(sections.get(5, {}).get("completed", [])),
        len(sections.get(10, {}).get("completed", [])), custom_count, custom_mode,
        (at5, played_total) if obsessed_all else None,
    )

    if year is not None:
        in_p, before_p, new_p, start_p = (f"from {year}", f"from before {year}",
                                          f"in {year}", "the start of the year")
    else:
        in_p, before_p, new_p, start_p = ("in the period", "from before the period",
                                          "in the period", "the start of the period")
    lines = [
        f"[b]{level} level {'completed' if goal['done'] else 'in progress'}[/b]",
        "",
        *([intro.strip(), ""] if intro.strip() else []),
        f"{microbadge(b['in_period'])}: Plays {in_p}.",
        f"{microbadge(b['before_period'])}: Plays {before_p}.",
        f"{microbadge(b['new_game'])}: New game {new_p}.",
        f"The number next to the game name is the number of plays at {start_p}.",
    ]

    def row(i, t):
        s, p = int(S[i]), int(P[i])
        before = min(s, t)
        strip = badge_strip([(b["before_period"], before), (b["in_period"], min(p, t - before))],
                            length=t, fill=b["slot"])
        start = microbadge(b["new_game"]) if s == 0 else str(s)
        return f"{strip}\t{m.at[i, 'name']}\t{start}"

    for t in targets:
        sec = sections[t]
        lines += ["", f"[b]{FD_SECTION_NAMES[t]}[/b]", "", f"[b]Progress: {len(sec['completed'])}/{y}[/b]"]
        lines += [row(i, t) for i in sec["completed"]]
        lines.append("")
        lines += [row(i, t) for i in sec["candidates"]]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


# ── T13: NxN ──────────────────────────────────────────────────────────────────
NXN_AUTO = "Auto"
NXN_DECLARED = "Declared"


def nxn_progress(
    plays: pd.DataFrame,
    ids,
    start=None,
    end=None,
    n: int = 10,
    declared=None,
    include_incomplete: bool = True,
) -> pd.DataFrame:
    """Per-game progress for an NxN challenge (e.g. 10x10).

    * Auto (``declared`` None): the N games in ``ids`` with the most plays in the
      period (ties: lower objectid first, so the pick is stable).
    * Declared: the games in ``declared`` (in that order, at most N), whatever
      their plays, so unplayed declared games show as 0.

    Columns: ``objectid``, ``plays`` (in the period), ``counted`` = min(plays, N),
    ``to_go`` = N − counted, ``done``.
    """
    n = int(n)
    counts = counts_in_period(plays, start, end, include_incomplete) if plays is not None else pd.Series(dtype="int64")
    if declared is not None:
        chosen = list(dict.fromkeys(int(i) for i in declared))[:n]
        out = pd.DataFrame({"objectid": chosen})
        out["plays"] = map_counts(out["objectid"], counts)
    else:
        pool = pd.DataFrame({"objectid": list(dict.fromkeys(int(i) for i in ids))})
        pool["plays"] = map_counts(pool["objectid"], counts)
        out = pool[pool["plays"] > 0].sort_values(["plays", "objectid"], ascending=[False, True]).head(n)
    out = out.reset_index(drop=True)
    out["counted"] = out["plays"].clip(upper=n).astype("int64")
    out["to_go"] = (n - out["counted"]).astype("int64")
    out["done"] = out["counted"] >= n
    return out


def nxn_summary(progress: pd.DataFrame, n: int) -> dict:
    """Totals for an NxN: games complete k/N, plays counted x/N², plays to go, %.

    Missing games (fewer than N picked) count as N plays to go each.
    """
    n = int(n)
    counted = int(progress["counted"].sum()) if not progress.empty else 0
    total = n * n
    return {
        "games_done": int(progress["done"].sum()) if not progress.empty else 0,
        "games_picked": len(progress),
        "counted": counted,
        "total": total,
        "to_go": total - counted,
        "pct": round(counted * 100 / total, 1) if total else 0.0,
        "complete": counted == total,
    }


def build_nxn_post(progress: pd.DataFrame, n: int, intro: str = "", links: bool = False,
                   star=STAR, nostar=NOSTAR) -> str:
    """BGG post for NxN: ``[b]Progress: counted/N²[/b]``, then one row per game
    (``nxn_progress`` + a ``name`` column): N stars (:star: per counted play) +
    TAB + plays in the period + TAB + name. Games not picked yet are rows of
    N :nostar: only."""
    n = int(n)
    s = nxn_summary(progress, n)
    lines = post_lines(intro, s["counted"], s["total"])
    for r in progress.itertuples():
        lines.append(post_row(stars(r.counted, n, star, nostar), game_ref(r.objectid, r.name, links), r.plays))
    lines += [stars(0, n, star, nostar)] * max(0, n - len(progress))
    return post_text(lines)


# ── T14: Staircase ────────────────────────────────────────────────────────────
SC_CASUAL = "Casual"
SC_INTERMEDIATE = "Intermediate"
SC_HARDCORE = "Hardcore"
SC_ANTITHETICAL = "Antithetical"
SC_MODES = [SC_CASUAL, SC_INTERMEDIATE, SC_HARDCORE, SC_ANTITHETICAL]


def staircase_total(n: int) -> int:
    """Plays a staircase of size N needs: N(N+1)/2 (size 10 = 55)."""
    n = int(n)
    return n * (n + 1) // 2


def staircase_progress(
    plays: pd.DataFrame,
    ids,
    start=None,
    end=None,
    n: int = 10,
    mode: str = SC_CASUAL,
    declared=None,
    declared_dates: dict | None = None,
    steps: dict | None = None,
    include_incomplete: bool = True,
) -> pd.DataFrame:
    """One row per step (N down to 1) of a Staircase challenge.

    * Casual: the N games in ``ids`` with the most plays in the period, most
      plays on the top step (ties: lower objectid first).
    * Intermediate / Hardcore: the ``declared`` games (at most N), sorted by plays,
      most on top. In Intermediate a game's plays only count from its date in
      ``declared_dates`` (``objectid`` → date) when that is after ``start``.
    * Antithetical: each game stays on the step given in ``steps`` (``objectid`` → step).

    Steps with no game have ``objectid`` NA and 0 plays. Columns: ``step``,
    ``objectid``, ``plays``, ``counted`` = min(plays, step), ``needed``, ``full``.
    """
    if mode not in SC_MODES:
        raise ValueError(f"Unknown Staircase mode: {mode!r}")
    n = int(n)
    have = plays is not None and not plays.empty

    def count(gid, frm):
        if not have:
            return 0
        c = counts_in_period(plays, frm, end, include_incomplete)
        return int(c.get(int(gid), 0))

    placed = {}  # step → (objectid, plays)
    if mode == SC_ANTITHETICAL:
        for gid, step in (steps or {}).items():
            step = int(step)
            if 1 <= step <= n and step not in placed:
                placed[step] = (int(gid), count(gid, start))
    else:
        if mode == SC_CASUAL:
            counts = counts_in_period(plays, start, end, include_incomplete) if have else pd.Series(dtype="int64")
            pool = [(int(g), int(counts.get(int(g), 0))) for g in dict.fromkeys(int(i) for i in ids)]
            pool = [p for p in pool if p[1] > 0]
        else:
            chosen = list(dict.fromkeys(int(i) for i in (declared or [])))[:n]
            dates = declared_dates or {}
            s0 = _day(start)
            pool = []
            for g in chosen:
                d = _day(dates.get(g)) if mode == SC_INTERMEDIATE else None
                frm = max(d, s0) if (d is not None and s0 is not None) else (d or s0)
                pool.append((g, count(g, frm)))
        pool.sort(key=lambda p: (-p[1], p[0]))
        for step, item in zip(range(n, 0, -1), pool[:n]):
            placed[step] = item

    rows = []
    for step in range(n, 0, -1):
        gid, p = placed.get(step, (None, 0))
        rows.append({"step": step, "objectid": gid, "plays": int(p)})
    out = pd.DataFrame(rows)
    out["objectid"] = out["objectid"].astype("Int64")
    out["counted"] = out[["plays", "step"]].min(axis=1).astype("int64")
    out["needed"] = (out["step"] - out["counted"]).astype("int64")
    out["full"] = out["needed"] == 0
    return out


def staircase_summary(progress: pd.DataFrame, n: int) -> dict:
    """Totals for a staircase: plays counted / N(N+1)/2, steps full, complete."""
    total = staircase_total(n)
    counted = int(progress["counted"].sum()) if not progress.empty else 0
    return {
        "counted": counted,
        "total": total,
        "to_go": total - counted,
        "pct": round(counted * 100 / total, 1) if total else 0.0,
        "steps_full": int(progress["full"].sum()) if not progress.empty else 0,
        "complete": counted == total,
    }


def build_staircase_post(progress: pd.DataFrame, n: int, intro: str = "", links: bool = False,
                         star=STAR, nostar=NOSTAR) -> str:
    """BGG post for a size-N Staircase (``staircase_progress`` + ``name``):
    ``[b]Progress: counted/N(N+1)/2[/b]``, then one row per step from the top:
    s stars + TAB + "step s" + TAB + name (no name on an empty step)."""
    s = staircase_summary(progress, n)
    lines = post_lines(intro, s["counted"], s["total"])
    for r in progress.itertuples():
        name = "" if pd.isna(r.objectid) else game_ref(r.objectid, r.name, links)
        lines.append(post_row(stars(r.counted, r.step, star, nostar), name, f"step {r.step}"))
    return post_text(lines)


def lifetime_staircase(counts: pd.Series, top: int | None = None) -> pd.DataFrame:
    """The Lifetime Staircase (T32): games by lifetime plays, most first (ties:
    lower objectid), the k-th game on step ``top − k + 1``. ``top`` defaults to the
    most-played game's count; a higher top is a staircase to aim for.

    One row per step from ``top`` down to 1: ``step``, ``objectid`` (NA past the
    last game), ``plays``, ``filled`` (plays ≥ step) and ``needed`` (plays to go)."""
    c = counts[counts > 0] if counts is not None else pd.Series(dtype="int64")
    order = sorted(((int(g), int(n)) for g, n in c.items()), key=lambda x: (-x[1], x[0]))
    top = int(top) if top else (order[0][1] if order else 0)
    rows = []
    for k, step in enumerate(range(top, 0, -1)):
        gid, p = order[k] if k < len(order) else (None, 0)
        rows.append({"step": step, "objectid": gid, "plays": p})
    out = pd.DataFrame(rows, columns=["step", "objectid", "plays"])
    out["objectid"] = out["objectid"].astype("Int64")
    out["plays"] = out["plays"].astype("int64")
    out["filled"] = out["plays"] >= out["step"]
    out["needed"] = (out["step"] - out["plays"]).clip(lower=0).astype("int64")
    return out


def build_lifetime_staircase_post(rows: pd.DataFrame, intro: str = "", links: bool = False,
                                  star=STAR, nostar=NOSTAR) -> str:
    """BGG post for the Lifetime Staircase (``lifetime_staircase`` + ``name``):
    ``[b]Progress: filled/top steps[/b]``, then one row per step from the top: one
    symbol + TAB + "step s (p plays)" + TAB + name; a gap shows ":nostar:", the
    plays still needed, and the game that would fill it in italics."""
    lines = post_lines(intro, int(rows["filled"].sum()), len(rows), " steps")
    for r in rows.itertuples():
        if pd.isna(r.objectid):
            lines.append(post_row(nostar, "", f"step {r.step}"))
        elif r.filled:
            lines.append(post_row(star, game_ref(r.objectid, r.name, links), f"step {r.step} ({r.plays} plays)"))
        else:
            lines.append(post_row(nostar, f"[i]{game_ref(r.objectid, r.name, links)}[/i]",
                                  f"step {r.step} ({r.plays} plays, {r.needed} to go)"))
    return post_text(lines)


def largest_staircase(counts) -> int:
    """Largest N where the k-th most-played game has at least N − k + 1 plays, for every k ≤ N.

    ``counts`` is any iterable of play counts (e.g. plays in the period per game).
    """
    c = sorted((int(x) for x in counts if int(x) > 0), reverse=True)
    best = 0
    for size in range(1, len(c) + 1):
        if all(c[k] >= size - k for k in range(size)):
            best = size
        else:
            break
    return best


# ── T15: H-Index ──────────────────────────────────────────────────────────────
def h_index(counts) -> int:
    """Largest h where the h-th most-played game has at least h plays (23, 21, 18, 9, 3 → 4)."""
    c = sorted((int(x) for x in counts), reverse=True)
    h = 0
    for rank, plays in enumerate(c, start=1):
        if plays >= rank:
            h = rank
        else:
            break
    return h


def h_index_plan(counts: pd.Series, target: int) -> pd.DataFrame:
    """Cheapest way to reach h-index ``target``.

    ``counts`` maps ``objectid`` → plays and should include every game in scope
    (0 for unplayed ones). The cheapest plan is always the ``target`` most-played
    games, each brought up to ``target`` plays. Returns those games (most played
    first; ties: lower objectid first) with ``rank``, ``plays`` and ``needed`` =
    max(0, target − plays). Fewer than ``target`` rows means there aren't enough
    games in scope.
    """
    target = int(target)
    df = pd.DataFrame({"objectid": counts.index.astype(int), "plays": counts.values.astype("int64")})
    df = df.sort_values(["plays", "objectid"], ascending=[False, True]).head(max(0, target))
    df = df.reset_index(drop=True)
    df.insert(0, "rank", range(1, len(df) + 1))
    df["needed"] = (target - df["plays"]).clip(lower=0).astype("int64")
    return df


def missing_plays(n, missing_badge=None) -> str:
    """How many plays a game still needs: ``[microbadge=ID] N`` when a microbadge
    id is set, else ``N to go``."""
    mb = str(missing_badge or "").strip()
    return f"{badge(mb)} {int(n)}" if mb else f"{int(n)} to go"


def build_h_index_post(plan: pd.DataFrame, target: int, intro: str = "", links: bool = False,
                       star=STAR, nostar=NOSTAR, missing_badge=None) -> str:
    """BGG post for H-Index (``h_index_plan`` + ``name``): ``[b]Progress: games at
    target/target[/b]``, then the top-h games. Games below h first (fewest missing
    plays first): to-do symbol + TAB + name + TAB + missing plays (``missing_plays``);
    then the games already at h: done symbol + TAB + name. When fewer than h games
    are in scope, each empty slot is a below-h row "(new game)" needing h plays."""
    t = int(target)
    done = int((plan["plays"] >= t).sum()) if len(plan) else 0
    lines = post_lines(intro, done, t)
    rows = [(int(r.needed), i, game_ref(r.objectid, r.name, links)) for i, r in enumerate(plan.itertuples())]
    rows += [(t, len(rows) + k, "(new game)") for k in range(max(0, t - len(plan)))]
    todo = sorted((r for r in rows if r[0] > 0), key=lambda r: (r[0], r[1]))
    for n, _, name in todo:
        lines.append(f"{badge(nostar)}\t{name}\t{missing_plays(n, missing_badge)}")
    for n, _, name in rows:
        if n == 0:
            lines.append(f"{badge(star)}\t{name}")
    return post_text(lines)


# ── T16: Diversity ────────────────────────────────────────────────────────────
DIV_ALL = "All games"
DIV_OWNED = "Owned only"
DIV_NTM = "New to me (NTM) only"
DIV_DUSTY = "Dusty only"
DIV_NTM_OR_DUSTY = "NTM or Dusty"
DIV_RESTRICTIONS = [DIV_ALL, DIV_OWNED, DIV_NTM, DIV_DUSTY, DIV_NTM_OR_DUSTY]


def drop_expansion_plays(plays: pd.DataFrame) -> pd.DataFrame:
    """Plays of base games only (rows with ``is_expansion`` True are dropped, if the column exists)."""
    if plays is None or "is_expansion" not in plays.columns:
        return plays
    return plays[~plays["is_expansion"].fillna(False).astype(bool)]


def diversity_games(
    plays: pd.DataFrame,
    start=None,
    end=None,
    owned_ids=(),
    include_expansions: bool = False,
    dusty_years: int = 3,
    include_incomplete: bool = True,
) -> pd.DataFrame:
    """One row per **different** game played between ``start`` and ``end``.

    Columns: ``objectid``, ``game_name``, ``plays`` (in the period), ``first_play``
    (first play in the period), and tags from the play history before ``start``:
    ``ntm`` (New To Me: no play before the start), ``dusty`` (played before, but
    not in the ``dusty_years`` years before the start) and ``owned``.
    Expansion plays are left out unless ``include_expansions``.
    """
    cols = ["objectid", "game_name", "plays", "first_play", "ntm", "dusty", "owned"]
    if plays is None or plays.empty:
        return pd.DataFrame(columns=cols)
    p = plays if include_expansions else drop_expansion_plays(plays)
    p = _complete_only(p, include_incomplete)
    sel = plays_in_period(p, start, end)
    if sel.empty:
        return pd.DataFrame(columns=cols)
    sel = sel.assign(_d=pd.to_datetime(sel["date"]).dt.normalize())
    name_col = "game_name" if "game_name" in sel else "objectid"
    out = sel.groupby("objectid").agg(
        game_name=(name_col, "first"), plays=("_d", "size"), first_play=("_d", "min")
    ).reset_index()
    s = _day(start)
    if s is None:
        out["ntm"], out["dusty"] = True, False
    else:
        before = p[pd.to_datetime(p["date"]).dt.normalize() < s]
        last_before = before.assign(_d=pd.to_datetime(before["date"]).dt.normalize()).groupby("objectid")["_d"].max()
        lb = map_dates(out["objectid"], last_before)
        out["ntm"] = lb.isna()
        cutoff = s - pd.DateOffset(years=int(dusty_years))
        out["dusty"] = lb.notna() & (lb < cutoff)
    out["owned"] = out["objectid"].isin(set(int(i) for i in owned_ids))
    out["plays"] = out["plays"].astype("int64")
    return out[cols].sort_values(["first_play", "objectid"]).reset_index(drop=True)


def diversity_filter(games: pd.DataFrame, restriction: str) -> pd.DataFrame:
    """Keep the games that count under a Diversity restriction (see DIV_RESTRICTIONS)."""
    if restriction == DIV_ALL:
        return games
    if restriction == DIV_OWNED:
        return games[games["owned"]]
    if restriction == DIV_NTM:
        return games[games["ntm"]]
    if restriction == DIV_DUSTY:
        return games[games["dusty"]]
    if restriction == DIV_NTM_OR_DUSTY:
        return games[games["ntm"] | games["dusty"]]
    raise ValueError(f"Unknown restriction: {restriction!r}")


def cumulative_distinct(games: pd.DataFrame) -> pd.DataFrame:
    """Running count of different games by date (from each game's ``first_play``)."""
    if games.empty:
        return pd.DataFrame(columns=["date", "distinct"])
    daily = games.groupby("first_play").size().sort_index().cumsum()
    return pd.DataFrame({"date": daily.index, "distinct": daily.values.astype("int64")})


def diversity_levels(previous_count: int) -> dict:
    """Diversity level → target. Easy = last period's different games + 3."""
    return {
        "Entry": 1,
        "Easy": int(previous_count) + 3,
        "Normal": 100,
        "Hard": 150,
        "Extreme": 200,
        "Obsessed": 250,
    }


def build_diversity_post(games: pd.DataFrame, target: int, intro: str = "", links: bool = False,
                         star=STAR, nostar=NOSTAR, per_row: int = 10) -> str:
    """BGG post for Diversity (``diversity_games`` after the restriction, + ``name``):
    ``[b]Progress: games/target[/b]``, then one row per different game in order of
    first play: :star: + TAB + its tag (NTM, Dusty or nothing) + TAB + name; then
    ``[b]Slots left (n)[/b]`` with the slots as rows of ``per_row`` :nostar:."""
    t = int(target)
    lines = post_lines(intro, len(games), t)
    for r in games.itertuples():
        tag = "NTM" if r.ntm else ("Dusty" if r.dusty else "")
        lines.append(post_row(badge(star), game_ref(r.objectid, r.name, links), tag))
    left = max(0, t - len(games))
    if left:
        lines += ["", f"[b]Slots left ({left})[/b]"]
        lines += [stars(0, min(per_row, left - i), star, nostar) for i in range(0, left, per_row)]
    return post_text(lines)


# ── T17: Magic Number ─────────────────────────────────────────────────────────
MN_ZERO = "Reach 0"
MN_FIXED = "Fixed number of games"
# checkpoint → share of the start number to cut
MN_CHECKPOINTS = {"Easy (−25%)": 0.25, "Normal (−50%)": 0.50, "Hard (−75%)": 0.75}


def magic_number(owned_ids, plays: pd.DataFrame, start=None, end=None,
                 include_incomplete: bool = True) -> dict:
    """Owned games never played, now and at the start.

    * ``now``: owned games with 0 lifetime plays up to ``end`` (None = all plays).
    * ``at_start``: owned games with no play before ``start``. This uses today's
      collection, because BGG doesn't say what you owned in the past.
    * ``played_since``: games in ``at_start`` that have been played since.
    Lists hold objectids, in the order of ``owned_ids``.
    """
    ids = list(dict.fromkeys(int(i) for i in owned_ids))
    have = plays is not None and not plays.empty
    now_c = counts_at(plays, end, include_incomplete) if have else pd.Series(dtype="int64")
    s = _day(start)
    start_c = (counts_at(plays, s - pd.Timedelta(days=1), include_incomplete)
               if have and s is not None else pd.Series(dtype="int64"))
    now = [i for i in ids if int(now_c.get(i, 0)) == 0]
    at_start = [i for i in ids if int(start_c.get(i, 0)) == 0]
    now_set = set(now)
    return {"now": now, "at_start": at_start,
            "played_since": [i for i in at_start if i not in now_set]}


def magic_checkpoint(at_start: int, now: int, checkpoint: str, fixed: int | None = None) -> dict:
    """Where the Magic Number has to get to for a checkpoint, and whether it's there.

    * ``Reach 0`` → target 0.
    * ``Easy / Normal / Hard`` → cut the start number by 25 / 50 / 75 %
      (target = floor(at_start × (1 − share))).
    * ``Fixed number of games`` → cut it by ``fixed`` games.

    Returns ``{"target", "done", "to_go", "reduction_pct"}``; reduction_pct is
    None when the number was already 0 at the start.
    """
    at_start, now = int(at_start), int(now)
    if checkpoint == MN_ZERO:
        target = 0
    elif checkpoint in MN_CHECKPOINTS:
        target = int(at_start * (1 - MN_CHECKPOINTS[checkpoint]) + 1e-9)
    elif checkpoint == MN_FIXED:
        target = max(0, at_start - int(fixed or 0))
    else:
        raise ValueError(f"Unknown checkpoint: {checkpoint!r}")
    reduction = None if at_start == 0 else round((1 - now / at_start) * 100, 1)
    return {"target": target, "done": now <= target, "to_go": max(0, now - target),
            "reduction_pct": reduction}


def build_magic_number_post(mn: dict, target: int, names: dict, first_plays: pd.Series | None = None,
                            intro: str = "", links: bool = False, star=STAR, nostar=NOSTAR) -> str:
    """BGG post for Magic Number (``magic_number`` output, the checkpoint ``target``):
    ``[b]Progress: played/needed[/b]`` (needed = start number − target), a line
    "Magic Number: start → now (checkpoint ≤ target)", then the games played since
    the start: :star: + TAB + first play ("Feb 19") + TAB + name, in order of first
    play, and the games still unplayed: :nostar: + TAB + name, by name."""
    first = first_plays if first_plays is not None else pd.Series(dtype="datetime64[ns]")
    start_n, now_n = len(mn["at_start"]), len(mn["now"])
    need = max(0, start_n - int(target))
    lines = post_lines(intro, len(mn["played_since"]), need)
    lines[-1:] = [f"Magic Number: {start_n} → {now_n} (checkpoint ≤ {int(target)})", ""]
    name = lambda g: game_ref(g, names.get(g, g), links)  # noqa: E731
    done = sorted(mn["played_since"], key=lambda g: (first.get(g, pd.Timestamp.max), str(names.get(g, g)).lower()))
    for g in done:
        d = first.get(g)
        lines.append(post_row(badge(star), name(g), f"{d:%b %d}" if d is not None and not pd.isna(d) else ""))
    for g in sorted(mn["now"], key=lambda g: str(names.get(g, g)).lower()):
        lines.append(post_row(badge(nostar), name(g)))
    return post_text(lines)


# ── T18: Deep Dive ────────────────────────────────────────────────────────────
DD_QUARTER, DD_CENTURY, DD_MILLENNIUM = 25, 100, 1000
DD_CUSTOM = "Custom"
# level → (quarters, centuries, millennia, zero-to-heroes among the centuries)
DEEP_DIVE_LEVELS = {
    "Easy":     (3, 1, 0, 0),
    "Normal":   (5, 2, 0, 0),
    "Hard":     (10, 3, 0, 1),
    "Ultimate": (15, 5, 1, 1),
}
DD_SCORE = {"quarters": 1, "centuries": 5, "millennia": 50}


def deep_dive(
    plays: pd.DataFrame,
    ids,
    start=None,
    end=None,
    every: bool = False,
    include_incomplete: bool = True,
) -> pd.DataFrame:
    """Deep Dive milestones reached in the period, per game.

    With B = lifetime plays before ``start`` and E = lifetime plays at ``end``,
    a milestone m counts when B < m <= E (it counts in the period it's *first*
    reached). Milestones are 25 (Quarter), 100 (Century) and 1000 (Millennium).
    With ``every`` (the Custom option) each further 25 (50, 75, …) is another
    Quarter and each further 100 (200, 300, …) another Century.
    Zero to Hero = B == 0 and E >= 100 (it is also a Quarter and a Century).

    Columns: ``objectid``, ``plays_before``, ``plays_at_end``, ``quarters``,
    ``centuries``, ``millennia``, ``zero_to_hero``, ``score``,
    ``date_25`` / ``date_100`` / ``date_1000`` (date of that lifetime play when
    reached in the period), ``next_milestone`` and ``to_go``.
    """
    m = milestones_in_period(plays, ids, start, end, (DD_QUARTER, DD_CENTURY, DD_MILLENNIUM),
                             include_incomplete)
    B, E = m["plays_before"], m["plays_at_end"]
    if every:
        m["quarters"] = (E // DD_QUARTER - B // DD_QUARTER).clip(lower=0)
        m["centuries"] = (E // DD_CENTURY - B // DD_CENTURY).clip(lower=0)
        m["millennia"] = (E // DD_MILLENNIUM - B // DD_MILLENNIUM).clip(lower=0)
        nxt = (E // DD_QUARTER + 1) * DD_QUARTER
        m["next_milestone"] = pd.array(nxt, dtype="Int64")
    else:
        m["quarters"] = m[f"reached_{DD_QUARTER}"].astype("int64")
        m["centuries"] = m[f"reached_{DD_CENTURY}"].astype("int64")
        m["millennia"] = m[f"reached_{DD_MILLENNIUM}"].astype("int64")
    m["quarters"] = m["quarters"].astype("int64")
    m["centuries"] = m["centuries"].astype("int64")
    m["millennia"] = m["millennia"].astype("int64")
    m["zero_to_hero"] = (B == 0) & (E >= DD_CENTURY)
    m["score"] = (m["quarters"] * DD_SCORE["quarters"] + m["centuries"] * DD_SCORE["centuries"]
                  + m["millennia"] * DD_SCORE["millennia"]).astype("int64")
    if not every:
        m["next_milestone"] = m["next_target"]
    m["to_go"] = (m["next_milestone"] - E).astype("Int64")
    drop = [c for c in m.columns if c.startswith("reached_")] + ["next_target"]
    return m.drop(columns=drop)


def deep_dive_totals(dd: pd.DataFrame) -> dict:
    """Quarters, Centuries, Millennia, Zero to Heroes and score over all games."""
    if dd.empty:
        return {"quarters": 0, "centuries": 0, "millennia": 0, "zero_to_hero": 0, "score": 0}
    return {
        "quarters": int(dd["quarters"].sum()),
        "centuries": int(dd["centuries"].sum()),
        "millennia": int(dd["millennia"].sum()),
        "zero_to_hero": int(dd["zero_to_hero"].sum()),
        "score": int(dd["score"].sum()),
    }


def deep_dive_goal(level: str, totals: dict, custom: tuple | None = None) -> dict:
    """Is a Deep Dive level met? ``custom`` = (quarters, centuries, millennia, zero_to_hero).

    Returns ``{"need": {...}, "left": {...}, "done": bool}``.
    """
    if level == DD_CUSTOM:
        q, c, mi, z = (int(x or 0) for x in (custom or (0, 0, 0, 0)))
    elif level in DEEP_DIVE_LEVELS:
        q, c, mi, z = DEEP_DIVE_LEVELS[level]
    else:
        raise ValueError(f"Unknown Deep Dive level: {level!r}")
    need = {"quarters": q, "centuries": c, "millennia": mi, "zero_to_hero": z}
    left = {k: max(0, v - int(totals.get(k, 0))) for k, v in need.items()}
    return {"need": need, "left": left, "done": not any(left.values())}



DD_POST_KINDS = (  # (column, heading, date column)
    ("quarters", "Quarters (25 plays)", "date_25"),
    ("centuries", "Centuries (100 plays)", "date_100"),
    ("millennia", "Millennia (1000 plays)", "date_1000"),
    ("zero_to_hero", "Zero to Hero (first play and 100 plays in the period)", "date_100"),
)


def build_deep_dive_post(dd: pd.DataFrame, need: dict, intro: str = "", links: bool = False,
                         star=STAR, nostar=NOSTAR) -> str:
    """BGG post for Deep Dive (``deep_dive`` output with a ``name`` column; ``need`` from
    ``deep_dive_goal``): ``[b]Progress: …[/b]`` with the count of each milestone kind
    (``got/needed``, or just ``got`` when the level needs none), then one section per kind
    the level needs or the period reached. A section lists the games that reached it,
    in order of the date: :star: + TAB + date (or ``N×`` with several) + TAB + name,
    then one :nostar: row per milestone still needed."""
    totals = deep_dive_totals(dd)
    parts, lines = [], [intro.strip(), ""] if intro and intro.strip() else []
    kinds = [k for k in DD_POST_KINDS if need.get(k[0]) or totals[k[0]]]
    for col, head, _ in kinds:
        word = head.split(" (")[0]
        parts.append(f"{totals[col]}/{need[col]} {word}" if need.get(col) else f"{totals[col]} {word}")
    lines += [f"[b]Progress: {', '.join(parts) or '0'}[/b]", ""]
    for col, head, date_col in kinds:
        lines.append(f"[b]{head}[/b]")
        got = dd[dd[col] > 0] if not dd.empty else dd
        if not got.empty:
            got = got.assign(reached=pd.to_datetime(got.get(date_col))).sort_values(["reached", "name"], na_position="last")
        for r in got.itertuples():
            n = int(getattr(r, col))
            d = getattr(r, "reached", pd.NaT)
            extra = f"{n}×" if n > 1 else ("" if pd.isna(d) else d.strftime("%Y-%m-%d"))
            lines.append(post_row(badge(star), game_ref(r.objectid, r.name, links), extra))
        lines += [badge(nostar)] * max(0, int(need.get(col) or 0) - totals[col])
        lines.append("")
    return post_text(lines)

# ── T19: Expansions ───────────────────────────────────────────────────────────
def expansion_base_links(things: list[dict], base_ids=None) -> pd.DataFrame:
    """Expansion → base game pairs from parsed ``/thing`` items (``bgg_api.parse_thing_links``).

    Uses the expansion's ``inbound`` boardgameexpansion links. An expansion linked
    to several base games gets one row per base game. With ``base_ids``, links to
    anything else (e.g. an expansion of an expansion) are dropped.
    Columns: ``expansion_id``, ``base_id``, ``base_name``.
    """
    keep = None if base_ids is None else set(int(i) for i in base_ids)
    rows = []
    for item in things:
        for lnk in item.get("links", []):
            if lnk.get("inbound") and (keep is None or int(lnk["id"]) in keep):
                rows.append({"expansion_id": int(item["id"]), "base_id": int(lnk["id"]),
                             "base_name": lnk.get("name", "")})
    out = pd.DataFrame(rows, columns=["expansion_id", "base_id", "base_name"])
    return out.drop_duplicates(["expansion_id", "base_id"]).reset_index(drop=True)


def expansions_challenge(
    owned_expansions: pd.DataFrame,
    links: pd.DataFrame,
    plays: pd.DataFrame,
    start=None,
    end=None,
    require_expansion_play: bool = False,
    include_incomplete: bool = True,
    unused_bases=(),
) -> pd.DataFrame:
    """One row per base game that has at least one owned expansion.

    * ``owned_expansions``: ``objectid``, ``name`` of the expansions you own.
    * ``links``: ``expansion_base_links()`` output.
    * ``base_plays`` = plays of the base game in the period; ``expansions_played`` =
      how many of its owned expansions have a play of their own in the period.
    * ``covered``: the base game was played in the period, or, with
      ``require_expansion_play``, at least one of its owned expansions was.
      A base game in ``unused_bases`` (played without its expansions, the
      "Expansion used" box unticked) is covered only by its expansions' own plays.

    Columns: ``base_id``, ``base_name``, ``expansions`` (names, "; "-joined),
    ``n_expansions``, ``base_plays``, ``expansions_played``, ``covered``.
    """
    cols = ["base_id", "base_name", "expansions", "n_expansions", "base_plays",
            "expansions_played", "covered"]
    if owned_expansions is None or owned_expansions.empty or links is None or links.empty:
        return pd.DataFrame(columns=cols)
    names = owned_expansions.drop_duplicates("objectid").set_index("objectid")["name"]
    lk = links[links["expansion_id"].isin(names.index)].copy()
    if lk.empty:
        return pd.DataFrame(columns=cols)
    counts = (counts_in_period(plays, start, end, include_incomplete)
              if plays is not None and not plays.empty else pd.Series(dtype="int64"))
    lk["exp_name"] = map_ids(lk["expansion_id"], names)
    lk["exp_played"] = map_counts(lk["expansion_id"], counts) > 0
    out = lk.groupby("base_id").agg(
        base_name=("base_name", "first"),
        expansions=("exp_name", lambda s: "; ".join(sorted(str(x) for x in s))),
        n_expansions=("expansion_id", "nunique"),
        expansions_played=("exp_played", "sum"),
    ).reset_index()
    out["base_plays"] = map_counts(out["base_id"], counts)
    out["expansions_played"] = out["expansions_played"].astype("int64")
    out["n_expansions"] = out["n_expansions"].astype("int64")
    unused = {int(b) for b in unused_bases}
    base_counts = (out["base_plays"] > 0) & ~out["base_id"].astype(int).isin(unused)
    out["covered"] = (out["expansions_played"] > 0) if require_expansion_play else (
        base_counts | (out["expansions_played"] > 0) & out["base_id"].astype(int).isin(unused))
    return out[cols].sort_values(["covered", "base_name"], ascending=[False, True]).reset_index(drop=True)


# ── T20 / T21: /thing details and played games outside the collection ─────────
DETAIL_LIST_COLS = ["mechanics", "categories", "families", "designers"]
DETAIL_COLUMNS = [
    "objectid", "name", "year", "year_int", "type", "rank", "thumbnail",
    "avgweight", "baverage", "playingtime", "mechanic", *DETAIL_LIST_COLS,
]
STATUS_NOT_IN_COLLECTION = "Not in collection"


def details_frame(things: list[dict]) -> pd.DataFrame:
    """``game_details`` from ``bgg_api.parse_thing_details`` output.

    One row per (game, mechanic) — games with no mechanic get one row with
    ``mechanic == ""`` — so the Mechanics tab keeps working. Per-game columns:
    ``year`` (string, "" when unknown, like the collection), ``year_int``,
    ``type``, ``rank`` and the link lists as tuples (hashable).
    """
    rows = []
    for t in things:
        base = {k: t.get(k) for k in ("objectid", "name", "type", "rank", "thumbnail",
                                       "avgweight", "baverage", "playingtime")}
        base["year"] = str(t["year"]) if t.get("year") else ""
        base["year_int"] = t.get("year")
        for k in DETAIL_LIST_COLS:
            base[k] = tuple(t.get(k) or ())
        for mech in base["mechanics"] or ("",):
            rows.append({**base, "mechanic": mech})
    df = pd.DataFrame(rows, columns=DETAIL_COLUMNS)
    df["year_int"] = pd.to_numeric(df["year_int"], errors="coerce")
    df["rank"] = pd.to_numeric(df["rank"], errors="coerce").astype("Int64")
    return df


def apply_thing_years(games: pd.DataFrame | None, details: pd.DataFrame | None) -> pd.DataFrame | None:
    """``games`` with ``year`` / ``year_int`` taken from ``/thing`` (``details``).

    BGG's collection ``<yearpublished>`` is the year of the *version* the user
    picked for that copy (Ra with a 2015 edition says 2015; the game is from
    1999). ``/thing`` gives the game's own first-published year, so it wins;
    a game ``/thing`` didn't return keeps the collection's year.
    """
    if games is None or games.empty or details is None or details.empty or "year_int" not in details:
        return games
    per_game = details.dropna(subset=["year_int"]).drop_duplicates("objectid")
    thing = pd.Series(per_game["year_int"].astype(int).values, index=per_game["objectid"].astype(int).values)
    thing = thing[thing > 0]
    out = games.copy()
    new = map_ids(out["objectid"].astype(int), thing)
    has = new.notna()
    src = "year_int" if "year_int" in out else "year" if "year" in out else None
    old = (pd.to_numeric(out[src], errors="coerce") if src
           else pd.Series(float("nan"), index=out.index))
    out["year_int"] = pd.to_numeric(new.where(has, old), errors="coerce")
    out["year"] = out["year_int"].map(lambda y: str(int(y)) if pd.notna(y) else "")
    return out


def unowned_played_ids(plays: pd.DataFrame | None, *known: pd.DataFrame | None) -> tuple:
    """Sorted ids of played games that aren't in any of the ``known`` frames
    (the collection, the expansions list…). A tuple, so it can be a cache key."""
    if plays is None or plays.empty:
        return ()
    seen = set()
    for df in known:
        if df is not None and not df.empty and "objectid" in df:
            seen |= set(df["objectid"].astype(int))
    return tuple(sorted(int(i) for i in set(plays["objectid"].astype(int)) - seen if i > 0))


def played_extra_games(ids, details: pd.DataFrame | None, plays: pd.DataFrame) -> pd.DataFrame:
    """Collection-shaped rows for played games outside the collection (T20).

    ``objectid``, ``name``, ``year``, ``year_int``, ``rank``, ``rating`` (None),
    ``numplays`` (lifetime logged plays), ``status`` = "Not in collection",
    ``own`` = False, ``is_expansion`` and the T21 link lists. Name, year and rank
    come from ``/thing``; a game BGG didn't return keeps the name from the play.
    """
    cols = ["objectid", "name", "year", "year_int", "rank", "rating", "numplays",
            "status", "own", "is_expansion", *DETAIL_LIST_COLS]
    ids = [int(i) for i in ids]
    if not ids:
        return pd.DataFrame(columns=cols)
    out = pd.DataFrame({"objectid": ids})
    per_game = (details.drop_duplicates("objectid").set_index("objectid")
                if details is not None and not details.empty else pd.DataFrame())
    play_names = (plays.groupby("objectid")["game_name"].first()
                  if "game_name" in plays and not plays.empty else pd.Series(dtype=object))

    def col(name, default=None):
        if name in per_game:
            return map_ids(out["objectid"], per_game[name], default)
        return pd.Series([default] * len(out), index=out.index, dtype=object)

    name = col("name", "")
    fallback = map_ids(out["objectid"], play_names, "")
    out["name"] = name.where(name.astype(bool), fallback)
    out["year"] = col("year", "").fillna("")
    out["year_int"] = pd.to_numeric(col("year_int"), errors="coerce")
    out["rank"] = pd.to_numeric(col("rank"), errors="coerce").astype("Int64")
    out["rating"] = None
    out["numplays"] = map_counts(out["objectid"], plays["objectid"].value_counts())
    out["status"] = STATUS_NOT_IN_COLLECTION
    out["own"] = False
    out["is_expansion"] = col("type", "").eq("boardgameexpansion")
    for k in DETAIL_LIST_COLS:
        out[k] = col(k, ())
    return out[cols].sort_values("name").reset_index(drop=True)


# ── Shared bits for the BGG post exports (Part C) ─────────────────────────────
def thing_tag(objectid) -> str:
    """BGG link to a game that shows its name: ``[thing=ID][/thing]``."""
    return f"[thing={int(objectid)}][/thing]"


def stars(done: int, total: int, star=STAR, nostar=NOSTAR) -> str:
    """``done`` :star: then :nostar: up to ``total``, separated by spaces.
    ``star`` / ``nostar`` may be emoji codes or microbadge ids."""
    done = max(0, min(int(done), int(total)))
    return badge_strip([(star, done)], length=int(total), fill=nostar)


def game_ref(objectid, name, links: bool = False) -> str:
    """How a post names a game: its name, or a ``[thing=ID][/thing]`` link."""
    return thing_tag(objectid) if links else str(name)


def post_row(symbols: str, name: str, extra=None) -> str:
    """One game row of a challenge post: symbols + TAB + extra info + TAB + name
    (no extra column when ``extra`` is None or empty)."""
    cells = [symbols] + ([str(extra)] if extra not in (None, "") else []) + [name or ""]
    return "\t".join(cells).rstrip("\t")


def post_lines(intro: str, done: int, total: int, suffix: str = "") -> list:
    """The top of a challenge post: optional intro + a blank line, then
    ``[b]Progress: done/total[/b]`` (``suffix`` inside the bold) and a blank line."""
    lines = [intro.strip(), ""] if intro and intro.strip() else []
    return lines + [f"[b]Progress: {int(done)}/{int(total)}{suffix}[/b]", ""]


def post_text(lines: list) -> str:
    """Join post lines, dropping trailing blank lines, ending with a newline."""
    lines = list(lines)
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


def first_play_dates(plays: pd.DataFrame, start=None, end=None,
                     include_incomplete: bool = True) -> pd.Series:
    """Date of each game's first play in the period (``objectid`` → Timestamp)."""
    sel = plays_in_period(plays, start, end, include_incomplete)
    if sel is None or sel.empty:
        return pd.Series(dtype="datetime64[ns]")
    return pd.to_datetime(sel["date"]).groupby(sel["objectid"]).min()


# ── T26: Centuries (Decades, Centuries, Millennia = Archaeologist) ─────────────
BAND_DECADES = "Decades"
BAND_CENTURIES = "Centuries"
BAND_MILLENNIA = "Millennia"
BAND_KINDS = {
    # kind: (band width, first rank, default last rank, open band after the last)
    BAND_DECADES: (10, 0, 100, False),
    BAND_CENTURIES: (100, 0, 2000, False),
    BAND_MILLENNIA: (1000, 1000, 10000, True),
}


def rank_bands(kind: str, last_rank: int | None = None, open_end: bool | None = None) -> list[tuple]:
    """Rank bands as ``(lo, hi)``: a game is in the band when ``lo < rank <= hi``.

    * Decades: 10-rank bands in the top 100 (10 bands).
    * Centuries: 100-rank bands down to ``last_rank`` (default 2000 → 20 bands).
    * Millennia (Archaeologist): 1,000-rank bands from 1,001 down to ``last_rank``
      (default 10,000), then an open band ``(last_rank, None)`` for everything deeper,
      as in docs/examples/archeology_2026.txt.
    """
    width, first, default_last, default_open = BAND_KINDS[kind]
    last = int(last_rank or default_last)
    bands = [(lo, lo + width) for lo in range(first, last, width)]
    if default_open if open_end is None else open_end:
        bands.append((last, None))
    return bands


def band_label(lo: int, hi: int | None, post: bool = False, kind: str = BAND_CENTURIES) -> str:
    """Band name: "101–200" in the app; in the post "(100,200]" for Centuries and
    Decades (the first band reads "(1,100]") and "(1000, 2000]" / "(10000, )" for
    Millennia, as in the example posts."""
    if not post:
        return f"{lo + 1:,}–{hi:,}" if hi is not None else f"{lo + 1:,}+"
    if kind == BAND_MILLENNIA:
        return f"({lo}, )" if hi is None else f"({lo}, {hi}]"
    return f"({max(lo, 1)},{hi}]" if hi is not None else f"({lo},)"


def centuries_progress(games: pd.DataFrame, plays: pd.DataFrame, bands: list[tuple],
                       start=None, end=None, per_band: int = 1,
                       include_incomplete: bool = True) -> pd.DataFrame:
    """One row per band (all bands, even with no games), in rank order.

    ``games`` are the games in scope (``objectid``, ``name``, ``rank``); unranked
    games are ignored. A game counts for its band when it has a play in the period.

    Columns: ``lo``, ``hi``, ``label``, ``played`` (ids in order of their first play
    in the period, then name), ``played_names``, ``n_played``, ``placed`` (the first
    ``per_band`` of ``played``), ``covered`` (n_played ≥ per_band), ``candidates``
    (unplayed ids in scope, best rank first), ``candidate_names``.
    """
    cols = ["lo", "hi", "label", "played", "played_names", "n_played", "placed",
            "covered", "candidates", "candidate_names"]
    g = games if games is not None else pd.DataFrame(columns=["objectid", "name", "rank"])
    g = g[pd.to_numeric(g.get("rank"), errors="coerce").notna()] if "rank" in g else g.iloc[0:0]
    g = g.drop_duplicates("objectid").copy()
    g["rank"] = pd.to_numeric(g["rank"]).astype("int64") if len(g) else pd.Series(dtype="int64")
    first = first_play_dates(plays, start, end, include_incomplete) if plays is not None else pd.Series(dtype="datetime64[ns]")
    g["first"] = map_dates(g["objectid"], first)
    rows = []
    for lo, hi in bands:
        inb = g[(g["rank"] > lo) & ((g["rank"] <= hi) if hi is not None else True)]
        played = inb[inb["first"].notna()].sort_values(["first", "name"], kind="stable")
        cand = inb[inb["first"].isna()].sort_values(["rank", "name"], kind="stable")
        ids = [int(i) for i in played["objectid"]]
        rows.append({
            "lo": lo, "hi": hi, "label": band_label(lo, hi),
            "played": ids, "played_names": [str(n) for n in played["name"]],
            "n_played": len(ids), "placed": ids[:per_band],
            "covered": len(ids) >= per_band,
            "candidates": [int(i) for i in cand["objectid"]],
            "candidate_names": [str(n) for n in cand["name"]],
        })
    return pd.DataFrame(rows, columns=cols).astype({"hi": object})


def centuries_summary(progress: pd.DataFrame, per_band: int = 1) -> dict:
    """Bands covered, games placed (at most ``per_band`` per band) and the totals."""
    n = len(progress)
    placed = int(progress["placed"].map(len).sum()) if n else 0
    covered = int(progress["covered"].sum()) if n else 0
    return {"bands": n, "covered": covered, "placed": placed,
            "needed": n * int(per_band), "done": n > 0 and covered == n}


def build_centuries_post(progress: pd.DataFrame, kind: str = BAND_CENTURIES,
                         per_band: int = 1, intro: str = "") -> str:
    """BGG post for Centuries / Decades (docs/examples/centuries_2026.txt) or
    Millennia = Archaeologist (docs/examples/archeology_2026.txt).

    * ``intro`` (optional) comes first, then a blank line.
    * Centuries / Decades: ``[b][i][c]Challenge completed[/c][/i][/b]`` once every
      band is covered, ``[b]Progress: placed/needed[/b]``, then one line per band:
      stars + TAB + "(lo,hi]" + TAB + the games (``[thing=ID][/thing]``, comma-separated).
      A band with no game yet has :nostar: and nothing after the label.
    * Millennia: no completed line, and the bands are separated by blank lines:
      stars + space + "(lo, hi]" + TAB + games.
    """
    s = centuries_summary(progress, per_band)
    lines = []
    if intro.strip():
        lines += [intro.strip(), ""]
    millennia = kind == BAND_MILLENNIA
    if s["done"] and not millennia:
        lines += ["[b][i][c]Challenge completed[/c][/i][/b]", ""]
    lines += [f"[b]Progress: {s['placed']}/{s['needed']}[/b]", ""]
    for _, r in progress.iterrows():
        hi = None if pd.isna(r["hi"]) else int(r["hi"])
        label = band_label(int(r["lo"]), hi, post=True, kind=kind)
        games = ", ".join(thing_tag(i) for i in r["placed"])
        st_ = stars(len(r["placed"]), per_band)
        if millennia:
            lines += [f"{st_} {label}\t{games}".rstrip(), ""]
        else:
            lines.append(f"{st_}\t{label}\t{games}".rstrip("\t"))
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"



# ── T22: Families / Categories / Mechanics ─────────────────────────────────────
FCM_KINDS = {"Family": "families", "Category": "categories", "Mechanic": "mechanics"}
FCM_LEVELS = {"Easy": 25, "Normal": 50, "Hard": 75, "Insane": 100}
FCM_CAP = 3  # at most 3 games count for each family / category / mechanic


# BGG family groups that describe the listing rather than the game itself
FCM_META_FAMILIES = ("Admin", "Crowdfunding", "Digital Implementations", "Misc",
                     "Players", "Versions & Editions")


def drop_meta_families(links: dict, prefixes=FCM_META_FAMILIES) -> dict:
    """``links`` without families like "Digital Implementations: Board Game Arena"
    or "Crowdfunding: Kickstarter" (matched on the part before the first colon)."""
    pre = set(prefixes)
    return {g: tuple(f for f in fams if f.split(":", 1)[0].strip() not in pre)
            for g, fams in links.items()}


def game_links(*frames: pd.DataFrame | None, col: str) -> dict:
    """``objectid`` → tuple of names in ``col`` (e.g. "designers") from
    ``game_details`` and/or ``played_extra`` frames. The first frame that knows a
    game wins; games with no data are left out."""
    out = {}
    for df in frames:
        if df is None or df.empty or col not in df:
            continue
        for oid, vals in zip(df["objectid"], df[col]):
            oid = int(oid)
            if oid not in out and isinstance(vals, (tuple, list)):
                out[oid] = tuple(v for v in vals if v)
    return out


def place_games(item_games: dict, cap: int = FCM_CAP, game_items: dict | None = None,
                order: dict | None = None, item_cost: dict | None = None) -> dict:
    """Place each game in at most one item, up to ``cap`` games per item.

    1. As many games as possible are placed (a maximum capacity-``cap``
       bipartite matching).
    2. Among those placements, games go to the items with the lowest
       ``item_cost`` (default: the item's number of games here). fcm_challenge
       passes each item's owned games, so a game prefers the item that is
       hardest to fill.
    3. When not every game fits, earlier games in ``order`` (e.g. first play
       date) are placed first.

    A min-cost maximum flow (successive shortest paths, Dijkstra with
    potentials): source → game (cost = the game's position in ``order``) →
    item (cost = ``item_cost`` × a weight bigger than any order sum) → sink
    (capacity ``cap``). Returns ``item → [objectid, …]`` for every item, each
    list in ``order``.
    """
    import heapq

    order = order or {}
    if game_items is None:
        game_items = {}
        for item, games in item_games.items():
            for g in games:
                game_items.setdefault(g, []).append(item)
    else:
        game_items = {g: [i for i in its if i in item_games and g in item_games[i]]
                      for g, its in game_items.items()}
        for item, games in item_games.items():
            for g in games:
                if item not in game_items.setdefault(g, []):
                    game_items[g].append(item)
    placed = {i: [] for i in item_games}
    games = sorted((g for g in game_items if game_items[g]), key=lambda g: (order.get(g, 0), g))
    if not games:
        return placed
    cost = item_cost if item_cost is not None else {i: len(gs) for i, gs in item_games.items()}
    items = sorted(item_games, key=lambda i: (cost.get(i, 0), str(i).lower()))
    rank = {g: k for k, g in enumerate(games)}
    weight = len(games) * len(games) + 1  # item cost always beats any change in order

    # nodes: 0 = source, 1 = sink, games, items; edge = [to, cap, cost, reverse index]
    S, T = 0, 1
    gnode = {g: 2 + k for k, g in enumerate(games)}
    inode = {i: 2 + len(games) + k for k, i in enumerate(items)}
    adj = [[] for _ in range(2 + len(games) + len(items))]

    def add(u, v, c, w):
        adj[u].append([v, c, w, len(adj[v])])
        adj[v].append([u, 0, -w, len(adj[u]) - 1])
    for g in games:
        add(S, gnode[g], 1, rank[g])
        for i in sorted(set(game_items[g]), key=lambda i: (cost.get(i, 0), str(i).lower())):
            add(gnode[g], inode[i], 1, int(cost.get(i, 0)) * weight)
    for i in items:
        add(inode[i], T, int(cap), 0)

    pot = [0] * len(adj)
    inf = float("inf")
    while True:
        dist = [inf] * len(adj)
        prev = [None] * len(adj)
        dist[S] = 0
        heap = [(0, S)]
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist[u]:
                continue
            for k, (v, c, w, _) in enumerate(adj[u]):
                if c > 0:
                    nd = d + w + pot[u] - pot[v]
                    if nd < dist[v]:
                        dist[v] = nd
                        prev[v] = (u, k)
                        heapq.heappush(heap, (nd, v))
        if dist[T] == inf:
            break
        for v in range(len(adj)):
            if dist[v] < inf:
                pot[v] += dist[v]
        v = T
        while v != S:
            u, k = prev[v]
            adj[u][k][1] -= 1
            adj[v][adj[u][k][3]][1] += 1
            v = u

    inv = {n: i for i, n in inode.items()}
    for g in games:
        for v, c, w, _ in adj[gnode[g]]:
            if v in inv and c == 0 and w >= 0:  # the forward edge was used
                placed[inv[v]].append(g)
    return {i: sorted(gs, key=lambda g: (order.get(g, 0), g)) for i, gs in placed.items()}


def fcm_challenge(scope_games: pd.DataFrame, links: dict, plays: pd.DataFrame,
                  start=None, end=None, cap: int = FCM_CAP,
                  include_incomplete: bool = True) -> pd.DataFrame:
    """One row per family / category / mechanic found among the games in scope.

    ``links`` is ``game_links(..., col=…)`` (``objectid`` → item names). A game
    counts when it's in scope and has a play in the period; it's placed in one item
    only (``place_games``: a maximum matching; ties go to the item with the fewest
    owned games, the hardest to fill). Columns: ``item``, ``placed``, ``placed_names``,
    ``n_placed``, ``played`` (all games played in the period in that item),
    ``n_played``, ``options`` (unplayed games in scope), ``option_names``,
    ``n_options``, ``n_owned`` (owned games in scope with that item; every game
    in scope when there's no ``own`` column). Sorted by placed games (most
    first), then item name.
    """
    cols = ["item", "placed", "placed_names", "n_placed", "played", "n_played",
            "options", "option_names", "n_options", "n_owned"]
    if scope_games is None or scope_games.empty or not links:
        return pd.DataFrame(columns=cols)
    names = scope_games.drop_duplicates("objectid").set_index("objectid")["name"].astype(str).to_dict()
    first = first_play_dates(plays, start, end, include_incomplete) if plays is not None else pd.Series(dtype="datetime64[ns]")
    played = {int(g) for g in first.index} & set(names)
    order = {int(g): d.value for g, d in first.items()}
    uniq = scope_games.drop_duplicates("objectid")
    owned = (set(uniq.loc[uniq["own"].fillna(False).astype(bool), "objectid"].astype(int))
             if "own" in uniq else set(names))
    item_all, item_played, item_owned = {}, {}, {}
    for g in names:
        for item in links.get(g, ()):
            item_all.setdefault(item, []).append(g)
            item_owned[item] = item_owned.get(item, 0) + (g in owned)
            if g in played:
                item_played.setdefault(item, []).append(g)
    placement = place_games(item_played, cap, {g: links.get(g, ()) for g in played}, order,
                            item_cost=item_owned)
    rows = []
    for item, games in item_all.items():
        pl = placement.get(item, [])
        pd_ = sorted(item_played.get(item, []), key=lambda g: (order.get(g, 0), names[g]))
        opts = sorted((g for g in games if g not in played), key=lambda g: names[g].lower())
        rows.append({
            "item": item, "placed": pl, "placed_names": [names[g] for g in pl], "n_placed": len(pl),
            "played": pd_, "n_played": len(pd_), "options": opts,
            "option_names": [names[g] for g in opts], "n_options": len(opts),
            "n_owned": item_owned.get(item, 0),
        })
    out = pd.DataFrame(rows, columns=cols)
    return out.sort_values(["n_placed", "item"], ascending=[False, True], kind="stable").reset_index(drop=True)


def fcm_games(items: pd.DataFrame, links: dict, names: dict | None = None) -> pd.DataFrame:
    """One row per game played in the period (from ``fcm_challenge`` output):
    ``objectid``, ``name``, ``placed_in`` (its item, "" when it couldn't be placed)
    and ``other_items`` (its other items, fewest owned games first). Sorted by
    name."""
    cols = ["objectid", "name", "placed_in", "other_items"]
    if items is None or items.empty:
        return pd.DataFrame(columns=cols)
    names = names or {}
    owned = dict(zip(items["item"], items["n_owned"])) if "n_owned" in items else {}
    where = {g: it for it, pl in zip(items["item"], items["placed"]) for g in pl}
    played = sorted({g for pl in items["played"] for g in pl})
    rows = []
    for g in played:
        here = where.get(g, "")
        others = sorted((i for i in set(links.get(g, ())) if i != here and i in owned),
                        key=lambda i: (owned.get(i, 0), str(i).lower()))
        rows.append({"objectid": g, "name": str(names.get(g, g)), "placed_in": here, "other_items": others})
    out = pd.DataFrame(rows, columns=cols)
    return out.sort_values("name", key=lambda c: c.str.lower(), kind="stable").reset_index(drop=True)


def fcm_summary(items: pd.DataFrame, per_item: int = 1) -> dict:
    """Games placed, items filled with at least ``per_item`` games, items found."""
    if items is None or items.empty:
        return {"placed": 0, "filled": 0, "items": 0, "played": 0}
    played = set()
    for g in items["played"]:
        played.update(g)
    return {"placed": int(items["n_placed"].sum()),
            "filled": int((items["n_placed"] >= int(per_item)).sum()),
            "items": len(items), "played": len(played)}


def build_fcm_post(items: pd.DataFrame, per_item: int, target: int, intro: str = "", links: bool = False,
                   star=STAR, nostar=NOSTAR, max_candidates: int = 3) -> str:
    """BGG post for Families / Categories / Mechanics (``fcm_challenge`` output):
    ``[b]Progress: games placed/level target[/b]``, then one ``[b]item[/b]`` section
    per item that has a placed game or an unplayed option (most placed first): a
    :star: + TAB + name row per placed game, then :nostar: rows up to ``per_item``;
    the first empty slot lists up to ``max_candidates`` options in italics."""
    s = fcm_summary(items, int(per_item))
    lines = post_lines(intro, s["placed"], int(target))
    if items is None or items.empty:
        return post_text(lines)
    for r in items.itertuples():
        if not r.n_placed and not r.n_options:
            continue
        lines.append(f"[b]{r.item}[/b]")
        for g, n in zip(r.placed, r.placed_names):
            lines.append(post_row(badge(star), game_ref(g, n, links)))
        for k in range(max(0, int(per_item) - int(r.n_placed))):
            cand = ", ".join(game_ref(g, n, links) for g, n in
                             list(zip(r.options, r.option_names))[:max_candidates]) if k == 0 else ""
            lines.append(post_row(badge(nostar), f"[i]{cand}[/i]" if cand else ""))
        lines.append("")
    return post_text(lines)


def _game_years(games: pd.DataFrame) -> pd.Series:
    """``objectid`` → year published (int) for games with a known year."""
    if games is None or games.empty:
        return pd.Series(dtype="int64")
    col = "year_int" if "year_int" in games else "year"
    yrs = pd.to_numeric(games[col], errors="coerce") if col in games else pd.Series(dtype=float)
    out = pd.Series(yrs.values, index=games["objectid"].astype(int).values).dropna()
    out = out[out > 0]
    return out[~out.index.duplicated()].astype("int64")


# ── T24: Through the Years ─────────────────────────────────────────────────────
def through_the_years(games: pd.DataFrame, plays: pd.DataFrame, first_year: int,
                      last_year: int, start=None, end=None, owned_ids=(),
                      include_expansions: bool = True, include_incomplete: bool = True) -> pd.DataFrame:
    """One row per year from ``first_year`` to ``last_year`` (all years, even empty).

    ``games`` are the games in scope with their year published (``year_int``).
    A year is covered when a game published that year has a play in the period
    (expansion plays count with the expansion's own year unless
    ``include_expansions`` is False). ``candidates`` are owned games
    (``owned_ids``) from that year without a play in the period, by name.

    Columns: ``year``, ``played`` (ids, by first play in the period then name),
    ``played_names``, ``covered``, ``candidates``, ``candidate_names``.
    """
    cols = ["year", "played", "played_names", "covered", "candidates", "candidate_names"]
    years = _game_years(games)
    names = (games.drop_duplicates("objectid").set_index("objectid")["name"].astype(str).to_dict()
             if games is not None and not games.empty else {})
    p = plays if include_expansions or plays is None else drop_expansion_plays(plays)
    first = first_play_dates(p, start, end, include_incomplete) if p is not None else pd.Series(dtype="datetime64[ns]")
    first = first[first.index.isin(years.index)]
    owned = {int(i) for i in owned_ids}
    rows = []
    for y in range(int(first_year), int(last_year) + 1):
        in_year = years[years == y].index
        played = sorted((int(g) for g in in_year if g in first.index),
                        key=lambda g: (first[g], names.get(g, "")))
        cand = sorted((int(g) for g in in_year if g in owned and g not in first.index),
                      key=lambda g: names.get(g, "").lower())
        rows.append({"year": y, "played": played, "played_names": [names.get(g, str(g)) for g in played],
                     "covered": bool(played), "candidates": cand,
                     "candidate_names": [names.get(g, str(g)) for g in cand]})
    return pd.DataFrame(rows, columns=cols)


# ── T25: Old but Good ──────────────────────────────────────────────────────────
OLD_BUT_GOOD_LEVELS = {"Easy": 9, "Normal": 18, "Hard": 27, "Extreme": 54, "Obsessed": 81}


def old_but_good(games: pd.DataFrame, plays: pd.DataFrame, cutoff_year: int,
                 start=None, end=None, owned_ids=(), include_incomplete: bool = True) -> dict:
    """Different games published before ``cutoff_year`` played in the period.

    Returns ``{"played": DataFrame(objectid, name, year, first_play, plays),
    "unplayed_owned": DataFrame(objectid, name, year)}``: the played old games
    (by first play in the period) and owned old games without a play in the
    period (oldest first). Games without a known year are left out.
    """
    years = _game_years(games)
    old = years[years < int(cutoff_year)]
    names = (games.drop_duplicates("objectid").set_index("objectid")["name"].astype(str)
             if games is not None and not games.empty else pd.Series(dtype=object))
    first = first_play_dates(plays, start, end, include_incomplete) if plays is not None else pd.Series(dtype="datetime64[ns]")
    counts = counts_in_period(plays, start, end, include_incomplete) if plays is not None and not plays.empty else pd.Series(dtype="int64")
    ids = pd.Series([int(g) for g in old.index if g in first.index], dtype="int64")
    played = pd.DataFrame({"objectid": ids})
    played["name"] = map_ids(ids, names, "").astype(str)
    played["year"] = map_ids(ids, old).astype("int64") if len(ids) else pd.Series(dtype="int64")
    played["first_play"] = map_dates(ids, first)
    played["plays"] = map_counts(ids, counts)
    played = played.sort_values(["first_play", "name"], kind="stable").reset_index(drop=True)
    uo = pd.Series([int(g) for g in old.index if g in {int(i) for i in owned_ids} and g not in first.index],
                   dtype="int64")
    unplayed = pd.DataFrame({"objectid": uo})
    unplayed["name"] = map_ids(uo, names, "").astype(str)
    unplayed["year"] = map_ids(uo, old).astype("int64") if len(uo) else pd.Series(dtype="int64")
    unplayed = unplayed.sort_values(["year", "name"], kind="stable").reset_index(drop=True)
    return {"played": played, "unplayed_owned": unplayed}


# ── T23: Favorite Designer ─────────────────────────────────────────────────────
def build_old_but_good_post(obg: dict, target: int, intro: str = "", links: bool = False,
                            star=STAR, nostar=NOSTAR) -> str:
    """BGG post for Old but Good (``old_but_good`` output): ``[b]Progress: played/target[/b]``
    (the real count, even past the target), then one row per old game played, in order of
    first play: :star: + TAB + year published + TAB + name; then one :nostar: row
    per slot still open."""
    t = int(target)
    pl = obg["played"]
    lines = post_lines(intro, len(pl), t)
    for r in pl.itertuples():
        lines.append(post_row(badge(star), game_ref(r.objectid, r.name, links), r.year))
    lines += [badge(nostar)] * max(0, t - len(pl))
    return post_text(lines)


DESIGNER_LEVELS = {
    # level: (designers needed with x games each, or designers needed with all owned games)
    "Easy": (1, None), "Normal": (3, None), "Hard": (4, 1), "Extreme": (5, 2), "Obsessed": (7, 3),
}
DESIGNER_SKIP = {"(Uncredited)"}
FDZ_EACH = "x games each"
FDZ_ALL = "All owned games"


def _designer_games(links: dict, ids) -> dict:
    """designer → [objectid, …] for the games in ``ids``."""
    out = {}
    for g in ids:
        for d in links.get(int(g), ()):
            if d and d not in DESIGNER_SKIP:
                out.setdefault(d, []).append(int(g))
    return out


def designer_options(scope_games: pd.DataFrame, links: dict, plays: pd.DataFrame,
                     start=None, end=None, owned_ids=(), include_incomplete: bool = True) -> pd.DataFrame:
    """Designers of the games in scope: ``designer``, ``played`` (different games
    played in the period), ``owned``, ``in_scope``. Most played first, then most owned."""
    cols = ["designer", "played", "owned", "in_scope"]
    if scope_games is None or scope_games.empty or not links:
        return pd.DataFrame(columns=cols)
    ids = [int(g) for g in scope_games["objectid"].drop_duplicates()]
    first = first_play_dates(plays, start, end, include_incomplete) if plays is not None else pd.Series(dtype="datetime64[ns]")
    played, owned = set(int(g) for g in first.index), {int(g) for g in owned_ids}
    rows = [{"designer": d, "played": len(set(gs) & played), "owned": len(set(gs) & owned),
             "in_scope": len(set(gs))} for d, gs in _designer_games(links, ids).items()]
    out = pd.DataFrame(rows, columns=cols)
    return out.sort_values(["played", "owned", "designer"], ascending=[False, False, True],
                           kind="stable").reset_index(drop=True)


def designer_progress(designers: list, targets: dict, scope_games: pd.DataFrame, links: dict,
                      plays: pd.DataFrame, start=None, end=None, owned_ids=(),
                      mode: str = FDZ_EACH, include_incomplete: bool = True) -> pd.DataFrame:
    """One row per chosen designer, in the order given.

    Different games by the designer, in scope, with a play in the period count
    (first play order). ``targets`` maps designer → x games; with ``mode`` =
    "All owned games" the target is the number of owned games by the designer and
    only owned games count. Columns: ``designer``, ``played``, ``played_names``,
    ``target``, ``done``, ``candidates`` (owned games not played in the period),
    ``candidate_names``.
    """
    cols = ["designer", "played", "played_names", "target", "done", "candidates", "candidate_names"]
    sg = scope_games if scope_games is not None else pd.DataFrame(columns=["objectid", "name"])
    names = sg.drop_duplicates("objectid").set_index("objectid")["name"].astype(str).to_dict() if len(sg) else {}
    first = first_play_dates(plays, start, end, include_incomplete) if plays is not None else pd.Series(dtype="datetime64[ns]")
    owned = {int(g) for g in owned_ids}
    by_d = _designer_games(links, list(names))
    rows = []
    for d in designers:
        games = sorted(set(by_d.get(d, [])))
        if mode == FDZ_ALL:
            games = [g for g in games if g in owned]
        played = sorted((g for g in games if g in first.index), key=lambda g: (first[g], names.get(g, "")))
        cand = sorted((g for g in games if g in owned and g not in first.index),
                      key=lambda g: names.get(g, "").lower())
        target = len(games) if mode == FDZ_ALL else int(targets.get(d, 0) or 0)
        rows.append({"designer": d, "played": played, "played_names": [names.get(g, str(g)) for g in played],
                     "target": target, "done": target > 0 and len(played) >= target,
                     "candidates": cand, "candidate_names": [names.get(g, str(g)) for g in cand]})
    return pd.DataFrame(rows, columns=cols)


def designer_summary(progress: pd.DataFrame, level: str | None = None, mode: str = FDZ_EACH) -> dict:
    """Games counted (each designer capped at its target) against the total target,
    designers done, and whether ``level`` is met."""
    if progress is None or progress.empty:
        return {"counted": 0, "needed": 0, "designers_done": 0, "level_done": False, "level_need": None}
    counted = int(sum(min(len(p), t) for p, t in zip(progress["played"], progress["target"])))
    needed = int(progress["target"].sum())
    done = int(progress["done"].sum())
    need = None
    if level in DESIGNER_LEVELS:
        need = DESIGNER_LEVELS[level][1 if mode == FDZ_ALL else 0]
    return {"counted": counted, "needed": needed, "designers_done": done,
            "level_done": need is not None and done >= need, "level_need": need}


# ── T46: Expansions BGG post ───────────────────────────────────────────────────
EXPANSION_LEVELS = {"Easy": 12, "Normal": 25, "Hard": 50, "Extreme": 75, "Obsessed": 125, "Insanity": 250}


def expansions_played(owned_expansions: pd.DataFrame, links: pd.DataFrame | None, plays: pd.DataFrame,
                      start=None, end=None, require_expansion_play: bool = False,
                      include_incomplete: bool = True, unused_bases=()) -> pd.DataFrame:
    """One row per owned expansion: does it count as played in the period?

    It counts when it has a logged play of its own in the period or, unless
    ``require_expansion_play``, when one of its base games (``links``) was played
    with the expansion (base games in ``unused_bases`` don't count).
    ``date`` = the first such play. Columns: ``objectid``, ``name``, ``counted``,
    ``date``; counted ones first by date, then the rest by name.
    """
    cols = ["objectid", "name", "counted", "date"]
    if owned_expansions is None or owned_expansions.empty:
        return pd.DataFrame(columns=cols)
    out = owned_expansions.drop_duplicates("objectid")[["objectid", "name"]].copy()
    out["objectid"] = out["objectid"].astype(int)
    first = first_play_dates(plays, start, end, include_incomplete) if plays is not None else pd.Series(dtype="datetime64[ns]")
    own = map_dates(out["objectid"], first)
    if not require_expansion_play and links is not None and not links.empty:
        lk = links[["expansion_id", "base_id"]].astype(int).copy()
        lk = lk[~lk["base_id"].isin({int(b) for b in unused_bases})]
        lk["date"] = map_dates(lk["base_id"], first)
        base_first = lk.dropna(subset=["date"]).groupby("expansion_id")["date"].min()
        base = map_dates(out["objectid"], base_first)
        own = pd.concat([own, base], axis=1).min(axis=1)
    out["date"] = pd.to_datetime(own)
    out["counted"] = out["date"].notna()
    out["_n"] = out["name"].astype(str).str.lower()
    done = out[out["counted"]].sort_values(["date", "_n"], kind="stable")
    rest = out[~out["counted"]].sort_values("_n", kind="stable")
    return pd.concat([done, rest])[cols].reset_index(drop=True)


def build_expansions_post(exp: pd.DataFrame, level: str, intro: str = "",
                          target: int | None = None) -> str:
    """BGG post like docs/examples/expansions_2025.txt.

    Intro, blank line, ``[b]Progress: n/target[/b]`` (target from
    ``EXPANSION_LEVELS``, or ``target`` for Custom), ``[b]Complete![/b]`` once
    reached, blank line, the counted expansions numbered ``1. :star: [thing=ID][/thing]``
    in the order they were played, then ``[b]Candidates:[/b]``, a blank line and
    the other owned expansions by name as ``:nostar:  Name``.
    """
    goal = int(target if target is not None else EXPANSION_LEVELS.get(level, 0))
    done = exp[exp["counted"]] if exp is not None and not exp.empty else pd.DataFrame(columns=["objectid", "name"])
    rest = exp[~exp["counted"]] if exp is not None and not exp.empty else pd.DataFrame(columns=["objectid", "name"])
    lines = []
    if intro.strip():
        lines += [intro.strip(), ""]
    lines.append(f"[b]Progress: {len(done)}/{goal}[/b]")
    if goal and len(done) >= goal:
        lines.append("[b]Complete![/b]")
    lines.append("")
    lines += [f"{i}. {STAR} {thing_tag(g)}" for i, g in enumerate(done["objectid"], 1)]
    if len(rest):
        lines += ["[b]Candidates:[/b]", ""]
        lines += [f"{NOSTAR}  {n}" for n in rest["name"]]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


def build_designer_post(progress: pd.DataFrame, intro: str = "", candidates: bool = True) -> str:
    """BGG post like docs/examples/designers_2026.txt.

    ``[b]Progress: counted/needed[/b]``, ``[i]Challenge completed![/i]`` once every
    designer has reached their target, a blank line, the optional intro and a blank
    line, then one line per designer: one star per game of the target (:star: for
    played, :nostar: for to go), ``[b]Designer[/b]:`` and the games played
    (``[thing=ID][/thing]``, comma-separated). With ``candidates``, a
    ``[b]Candidates[/b]`` block lists the owned games not played yet for the
    designers still short.
    """
    s = designer_summary(progress)
    lines = [f"[b]Progress: {s['counted']}/{s['needed']}[/b]"]
    if s["needed"] and s["counted"] >= s["needed"]:
        lines.append("[i]Challenge completed![/i]")
    lines.append("")
    if intro.strip():
        lines += [intro.strip(), ""]
    for r in progress.itertuples():
        games = ", ".join(thing_tag(g) for g in r.played)
        lines.append(f"{stars(len(r.played), r.target)} [b]{r.designer}[/b]: {games}".rstrip())
    todo = [r for r in progress.itertuples() if not r.done and r.candidate_names]
    if candidates and todo:
        lines += ["", "[b]Candidates[/b]"]
        lines += [f"{NOSTAR} [b]{r.designer}[/b]: {', '.join(r.candidate_names)}" for r in todo]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


def build_through_the_years_post(tty: pd.DataFrame, intro: str = "", max_candidates: int = 3) -> str:
    """BGG post like docs/examples/through_the_years_2026.txt.

    Optional intro, ``[b]Progress: covered/years[/b]`` (``: Complete!`` inside the
    bold once every year is covered), a blank line, then one line per year:
    ``:star: 1995 [thing=ID][/thing]`` with the first game played that year, or
    ``:nostar: 1996`` followed by up to ``max_candidates`` owned candidates in
    italics (the example's note: list the candidates at the start of the year).
    """
    n, cov = len(tty), int(tty["covered"].sum()) if len(tty) else 0
    lines = []
    if intro.strip():
        lines += [intro.strip(), ""]
    lines += [f"[b]Progress: {cov}/{n}{': Complete!' if n and cov == n else ''}[/b]", ""]
    for r in tty.itertuples():
        if r.covered:
            lines.append(f"{STAR} {r.year} {thing_tag(r.played[0])}")
        else:
            cand = ", ".join(r.candidate_names[:max_candidates])
            lines.append(f"{NOSTAR} {r.year}" + (f" [i]{cand}[/i]" if cand else ""))
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


# ── Play Calendar BGG post ─────────────────────────────────────────────────────
CAL_BADGES = {"done": 39148, "open": 39149}
CAL_BADGE_LEGEND = {"done": "Date completed (target reached)", "open": "Date still missing"}


def play_calendar_days(plays: pd.DataFrame, start=None, end=None, target: int = 3,
                       include_incomplete: bool = True) -> pd.DataFrame:
    """The missing dates of a Play Calendar challenge: every day-month (Feb 29
    included, even in a non-leap year) with no play logged before ``start``, any year.

    Columns: ``month``, ``day``, ``label`` ("jan-17"), ``in_period`` (plays on that
    date in the period: the stars), ``done`` (in_period ≥ ``target``) and
    ``status``: "done" or "open". Calendar order.
    """
    cal = pd.DataFrame({"d": pd.date_range("2024-01-01", "2024-12-31", freq="D")})
    cal["mmdd"] = cal["d"].dt.strftime("%m-%d")

    def per_day(sel):
        if sel is None or sel.empty:
            return pd.Series(dtype="int64")
        return pd.to_datetime(sel["date"]).dt.strftime("%m-%d").value_counts()

    s = _day(start)
    before = per_day(plays_in_period(plays, None, s - pd.Timedelta(days=1), include_incomplete)
                     if s is not None and plays is not None else None)
    during = per_day(plays_in_period(plays, start, end, include_incomplete) if plays is not None else None)
    cal = cal[map_counts(cal["mmdd"], before) == 0].copy()
    cal["in_period"] = map_counts(cal["mmdd"], during)
    cal["month"], cal["day"] = cal["d"].dt.month, cal["d"].dt.day
    cal["label"] = cal["d"].dt.strftime("%b-%d").str.lower()
    cal["done"] = cal["in_period"] >= int(target)
    cal["status"] = cal["done"].map({True: "done", False: "open"})
    return cal[["month", "day", "label", "in_period", "done", "status"]].reset_index(drop=True)


def play_calendar_goal(n_days: int, share: float = 0.5) -> int:
    """Days to complete: ``share`` of the missing days, rounded up (49 × 50 % → 25)."""
    import math
    return int(math.ceil(n_days * float(share) - 1e-9))


def build_play_calendar_post(days: pd.DataFrame, target: int = 3, goal: int | None = None,
                             intro: str = "", badges: dict | None = None) -> str:
    """BGG post like docs/examples/play_calendar_2026.txt.

    Intro, a blank line, ``Progress: done/goal``, two blank lines, then one row per
    missing date: badge (39148 completed, 39149 still missing) + TAB + "jan-17" +
    TAB + ``target`` stars (:star: per play on that date in the period, :nostar:
    for the rest), months separated by a blank line.
    """
    b = dict(CAL_BADGES)
    b.update(badges or {})
    goal = play_calendar_goal(len(days)) if goal is None else int(goal)
    lines = []
    if intro.strip():
        lines += [intro.strip(), ""]
    lines += [f"Progress: {int(days['done'].sum()) if len(days) else 0}/{goal}", "", ""]
    prev_month = None
    for r in days.itertuples():
        if prev_month is not None and r.month != prev_month:
            lines.append("")
        prev_month = r.month
        lines.append(f"{microbadge(b[r.status])}\t{r.label}\t{stars(r.in_period, target)}")
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


# ── Play Purge BGG post ────────────────────────────────────────────────────────
def default_challenge_year(today=None) -> int:
    """The challenge year a setting starts on: next year in December (people
    prepare their lists then), otherwise this year."""
    d = pd.Timestamp(today) if today is not None else pd.Timestamp.today()
    return d.year + 1 if d.month == 12 else d.year


def purge_cutoff(n_years: int, year: int) -> pd.Timestamp:
    """Cutoff for "not played in the last ``n_years`` years" before ``year``:
    Dec 31 of ``year - n_years - 1`` (n = 1 in 2026 → 2024-12-31)."""
    return pd.Timestamp(int(year) - int(n_years) - 1, 12, 31)


def purge_since_text(cutoff, year: int) -> str:
    """How the post's intro words the cutoff: "didn't play in 2025",
    "didn't play in 2024–2025", or "haven't played since 2024-06-30"."""
    c = pd.Timestamp(cutoff)
    if (c.month, c.day) != (12, 31) or c.year + 1 >= int(year):
        return f"haven't played since {c.date()}"
    first, last = c.year + 1, int(year) - 1
    return f"didn't play in {first}" if first == last else f"didn't play in {first}–{last}"


def play_purge_list(games: pd.DataFrame, plays: pd.DataFrame, cutoff, start=None, end=None,
                    include_incomplete: bool = True) -> pd.DataFrame:
    """Games in ``games`` (e.g. owned) not played after ``cutoff`` as of ``start``:
    their last play before ``start`` is on or before ``cutoff``, or they were never
    played. Columns: ``objectid``, ``name``, ``last_play`` (before the start, NaT if
    never), ``last_year`` (its year, or None), ``played`` (a play in the period).
    Sorted by last play (never-played first), then name.
    """
    cols = ["objectid", "name", "last_play", "last_year", "played"]
    if games is None or games.empty:
        return pd.DataFrame(columns=cols)
    g = games.drop_duplicates("objectid")[["objectid", "name"]].copy()
    g["objectid"] = g["objectid"].astype(int)
    s = _day(start)
    before = plays_in_period(plays, None, s - pd.Timedelta(days=1) if s is not None else None,
                             include_incomplete) if plays is not None else None
    last = (pd.to_datetime(before["date"]).groupby(before["objectid"]).max()
            if before is not None and not before.empty else pd.Series(dtype="datetime64[ns]"))
    g["last_play"] = map_dates(g["objectid"], last)
    cut = _day(cutoff)
    g = g[g["last_play"].isna() | (g["last_play"] <= cut)].copy()
    g["last_year"] = g["last_play"].dt.year.astype("Int64")
    first = first_play_dates(plays, start, end, include_incomplete) if plays is not None else pd.Series(dtype="datetime64[ns]")
    g["played"] = g["objectid"].isin(set(int(i) for i in first.index))
    g["_n"] = g["name"].astype(str).str.lower()
    g = g.sort_values(["last_play", "_n"], na_position="first", kind="stable")
    return g[cols].reset_index(drop=True)


def build_play_purge_post(lst: pd.DataFrame, goal: int, intro: str = "") -> str:
    """BGG post like docs/examples/play_purge_2026.txt.

    Intro, a blank line, ``[b][i]Progress: played/goal[/i][/b]``, then the games
    grouped under their last-play year (``[b]2023[/b]``; never-played games under
    ``[b]Never played[/b]`` first), each as :star: (played in the period) or
    :nostar: + TAB + name, with a blank line between groups.
    """
    lines = []
    if intro.strip():
        lines += [intro.strip(), ""]
    lines.append(f"[i]Progress: {int(lst['played'].sum()) if len(lst) else 0}/{int(goal)}[/i]")
    lines[-1] = f"[b]{lines[-1]}[/b]"
    prev = object()
    for r in lst.itertuples():
        year = "Never played" if pd.isna(r.last_year) else str(int(r.last_year))
        if year != prev:
            lines += ["", f"[b]{year}[/b]"]
            prev = year
        lines.append(f"{STAR if r.played else NOSTAR}\t{r.name}")
    return "\n".join(lines) + "\n"



# ── Played Each Year: streaks ──────────────────────────────────────────────────
def play_streaks(plays: pd.DataFrame | None, end_year: int) -> pd.Series:
    """``objectid`` → streak: consecutive calendar years with at least one play,
    counting back from ``end_year`` (0 when the game wasn't played in
    ``end_year``). Only games with a streak of 1+ are listed; int64."""
    if plays is None or plays.empty:
        return pd.Series(dtype="int64")
    years = pd.to_datetime(plays["date"]).dt.year
    per_game = pd.DataFrame({"objectid": plays["objectid"].astype(int), "year": years}).drop_duplicates()
    sets = per_game.groupby("objectid")["year"].agg(set)
    out = {}
    end = int(end_year)
    for g, ys in sets.items():
        n = 0
        while end - n in ys:
            n += 1
        if n:
            out[int(g)] = n
    return pd.Series(out, dtype="int64")


def build_played_each_year_post(streaks: pd.Series, played_this_year, names: dict, year: int,
                                min_streak: int = 4, at_least: int | None = None, intro: str = "",
                                links: bool = False, star=STAR, nostar=NOSTAR) -> str:
    """BGG post for Played Each Year: the games whose streak up to ``year − 1`` is
    at least ``min_streak`` years (``play_streaks(plays, year - 1)``), grouped by
    streak, longest first (``[b]8 years (2018–2025)[/b]``): :star: + TAB + name when
    played in ``year``, :nostar: when still needed. Progress = those games played
    in ``year`` / ``at_least`` ("at least M games with a streak of N years"), or /
    all of them when ``at_least`` is empty."""
    year, n = int(year), int(min_streak)
    played = {int(g) for g in played_this_year}
    elig = streaks[streaks >= n] if streaks is not None else pd.Series(dtype="int64")
    total = int(at_least) if at_least else len(elig)
    done = sum(1 for g in elig.index if int(g) in played)
    lines = post_lines(intro, done, total)
    by = lambda g: str(names.get(g, g)).lower()  # noqa: E731
    for k in sorted(set(int(v) for v in elig.values), reverse=True):
        lines.append(f"[b]{k} years ({year - k}–{year - 1})[/b]")
        for g in sorted((int(g) for g in elig[elig == k].index), key=by):
            lines.append(post_row(badge(star if g in played else nostar), game_ref(g, names.get(g, g), links)))
        lines.append("")
    return post_text(lines)


# ── T27: Jan 1 ranking snapshot ────────────────────────────────────────────────
RANKS_LIVE = "Live"
RANKS_JAN1 = "Jan 1 snapshot"


def snapshot_date(start) -> str:
    """The snapshot a challenge uses: Jan 1 of its start year, as YYYY-01-01."""
    return f"{pd.Timestamp(start).year}-01-01"


def read_rank_snapshot(path_or_buffer) -> pd.Series:
    """``objectid`` → overall rank (int64) from a data/ranks/*.csv file (ID, Rank)."""
    df = pd.read_csv(path_or_buffer, dtype={"ID": "int64", "Rank": "int64"})
    if df.empty:
        return pd.Series(dtype="int64")
    return pd.Series(df["Rank"].values, index=df["ID"].values, dtype="int64")


def apply_rank_snapshot(games: pd.DataFrame | None, ranks: pd.Series | None) -> pd.DataFrame | None:
    """``games`` with ``rank`` from the snapshot. A game missing from it wasn't
    ranked that day, so its rank is empty (live ranks don't fill it in)."""
    if games is None or ranks is None:
        return games
    out = games.copy()
    if len(out):
        out["rank"] = pd.to_numeric(map_ids(out["objectid"].astype(int), ranks), errors="coerce").astype("Int64")
    else:
        out["rank"] = pd.Series(dtype="Int64")
    return out
