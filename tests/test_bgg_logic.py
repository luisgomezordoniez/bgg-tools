import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import counts_at, counts_in_period, plays_in_period  # noqa: E402


@pytest.fixture
def plays():
    # One row per play, like fetch_plays returns.
    rows = [
        ("2025-12-31", 1, "Azul", False),
        ("2026-01-01", 1, "Azul", False),
        ("2026-01-01", 2, "Brass", False),
        ("2026-03-15", 1, "Azul", True),   # incomplete
        ("2026-06-30", 2, "Brass", False),
        ("2026-12-31", 3, "Cascadia", False),
        ("2027-01-01", 3, "Cascadia", False),
    ]
    df = pd.DataFrame(rows, columns=["date", "objectid", "game_name", "incomplete"])
    df["date"] = pd.to_datetime(df["date"])
    return df


# ── plays_in_period ───────────────────────────────────────────────────────────
def test_period_includes_both_end_days(plays):
    out = plays_in_period(plays, "2026-01-01", "2026-12-31")
    assert len(out) == 5
    assert out["date"].min() == pd.Timestamp("2026-01-01")
    assert out["date"].max() == pd.Timestamp("2026-12-31")


def test_period_accepts_dates_and_datetimes(plays):
    import datetime as dt
    a = plays_in_period(plays, dt.date(2026, 1, 1), dt.datetime(2026, 12, 31, 18, 30))
    b = plays_in_period(plays, "2026-01-01", "2026-12-31")
    assert len(a) == len(b) == 5


def test_period_open_ends(plays):
    assert len(plays_in_period(plays)) == len(plays)
    assert len(plays_in_period(plays, start="2026-07-01")) == 2
    assert len(plays_in_period(plays, end="2025-12-31")) == 1


def test_period_can_drop_incomplete(plays):
    assert len(plays_in_period(plays, "2026-01-01", "2026-12-31", include_incomplete=False)) == 4


def test_period_without_incomplete_column(plays):
    no_col = plays.drop(columns=["incomplete"])
    assert len(plays_in_period(no_col, "2026-01-01", "2026-12-31", include_incomplete=False)) == 5


def test_period_empty_inputs():
    empty = pd.DataFrame(columns=["date", "objectid"])
    assert plays_in_period(empty, "2026-01-01", "2026-12-31").empty
    assert counts_in_period(empty).empty


def test_period_does_not_modify_input(plays):
    before = plays.copy()
    plays_in_period(plays, "2026-01-01", "2026-06-30", include_incomplete=False)
    pd.testing.assert_frame_equal(plays, before)


# ── counts_at ─────────────────────────────────────────────────────────────────
def test_counts_at_includes_the_day(plays):
    c = counts_at(plays, "2026-01-01")
    assert c.to_dict() == {1: 2, 2: 1}


def test_counts_at_day_before_start(plays):
    start = pd.Timestamp("2026-01-01")
    c = counts_at(plays, start - pd.Timedelta(days=1))
    assert c.to_dict() == {1: 1}


def test_counts_at_none_is_lifetime(plays):
    assert counts_at(plays).to_dict() == {1: 3, 2: 2, 3: 2}


def test_counts_at_excluding_incomplete(plays):
    assert counts_at(plays, "2026-12-31", include_incomplete=False).to_dict() == {1: 2, 2: 2, 3: 1}


def test_counts_at_before_any_play(plays):
    c = counts_at(plays, "2000-01-01")
    assert c.empty
    assert c.reindex([1, 2], fill_value=0).tolist() == [0, 0]


def test_milestone_reached_in_period(plays):
    # Deep Dive / Five and Dime style: reached t in period when B < t <= E
    start, end, t = pd.Timestamp("2026-01-01"), pd.Timestamp("2026-12-31"), 2
    ids = [1, 2, 3]
    b = counts_at(plays, start - pd.Timedelta(days=1)).reindex(ids, fill_value=0)
    e = counts_at(plays, end).reindex(ids, fill_value=0)
    reached = [i for i in ids if b[i] < t <= e[i]]
    assert reached == [1, 2]
