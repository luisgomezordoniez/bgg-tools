"""Regression tests: no game reaches a milestone, or there are no plays at all.

pandas 3 raised "Cannot cast DatetimeArray to dtype float64" when
Series.map() got an empty datetime Series (Deep Dive crash on Streamlit Cloud).
"""
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import (  # noqa: E402
    deep_dive, deep_dive_totals, diversity_games, map_counts, map_dates, map_ids,
    milestones_in_period,
)


def make(rows):
    out = []
    for date, gid, n in rows:
        out += [(date, gid, f"G{gid}", False)] * n
    df = pd.DataFrame(out, columns=["date", "objectid", "game_name", "incomplete"])
    df["date"] = pd.to_datetime(df["date"])
    return df


START, END = "2026-01-01", "2026-12-31"
EMPTY = make([])


# ── the helpers ───────────────────────────────────────────────────────────────
def test_map_dates_with_empty_mapper_gives_nat():
    keys = pd.Series([1, 2])
    out = map_dates(keys, pd.Series(dtype="datetime64[ns]"))
    assert str(out.dtype).startswith("datetime64") and out.isna().all()


def test_map_dates_with_empty_keys():
    out = map_dates(pd.Series([], dtype="int64"), pd.Series(dtype="datetime64[ns]"))
    assert out.empty and str(out.dtype).startswith("datetime64")


def test_map_counts_fills_zero_and_is_int():
    out = map_counts(pd.Series([1, 2, 3]), pd.Series({2: 5}))
    assert list(out) == [0, 5, 0] and out.dtype == "int64"
    assert list(map_counts(pd.Series([1]), pd.Series(dtype="int64"))) == [0]


def test_map_ids_keeps_index():
    keys = pd.Series([7, 8], index=[10, 20])
    assert map_ids(keys, {7: "a"}).to_dict() == {10: "a", 20: None}


# ── milestones nobody reaches ─────────────────────────────────────────────────
@pytest.mark.parametrize("target", [25, 100, 1000])
def test_milestone_nobody_reaches(target):
    plays = make([("2026-02-01", 1, 3), ("2025-02-01", 2, 1)])
    m = milestones_in_period(plays, [1, 2], START, END, (target,))
    assert not m[f"reached_{target}"].any()
    assert m[f"date_{target}"].isna().all()
    assert str(m[f"date_{target}"].dtype).startswith("datetime64")


def test_deep_dive_quarter_but_no_century_or_millennium():
    plays = make([("2025-06-01", 1, 20), ("2026-06-01", 1, 10)])  # 20 → 30
    d = deep_dive(plays, [1], START, END)
    assert deep_dive_totals(d) == {"quarters": 1, "centuries": 0, "millennia": 0,
                                   "zero_to_hero": 0, "score": 1}
    assert d["date_100"].isna().all() and d["date_1000"].isna().all()


def test_deep_dive_nobody_reaches_anything():
    plays = make([("2026-06-01", 1, 3), ("2026-06-01", 2, 1)])
    d = deep_dive(plays, [1, 2], START, END)
    assert deep_dive_totals(d)["score"] == 0
    assert list(d["to_go"]) == [22, 24]


def test_deep_dive_every_mode_nobody_reaches_anything():
    d = deep_dive(make([("2026-06-01", 1, 3)]), [1], START, END, every=True)
    assert deep_dive_totals(d)["score"] == 0


# ── no plays at all ───────────────────────────────────────────────────────────
def test_milestones_with_empty_plays():
    m = milestones_in_period(EMPTY, [1, 2], START, END, (5, 10, 25, 100, 1000))
    assert list(m["plays_at_end"]) == [0, 0]
    assert m[["date_5", "date_1000"]].isna().all().all()


def test_milestones_with_no_games():
    m = milestones_in_period(EMPTY, [], START, END, (25,))
    assert m.empty


def test_deep_dive_with_empty_plays():
    d = deep_dive(EMPTY, [1], START, END)
    assert deep_dive_totals(d)["score"] == 0 and list(d["next_milestone"]) == [25]


def test_diversity_when_nothing_was_played_before_the_start():
    g = diversity_games(make([("2026-02-01", 1, 1)]), START, END)
    assert g.iloc[0]["ntm"] and not g.iloc[0]["dusty"]
