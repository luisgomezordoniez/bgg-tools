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
