import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import MN_FIXED, MN_ZERO, magic_checkpoint, magic_number  # noqa: E402


def make(rows):
    out = []
    for date, gid, n in rows:
        out += [(date, gid, f"G{gid}", False)] * n
    df = pd.DataFrame(out, columns=["date", "objectid", "game_name", "incomplete"])
    df["date"] = pd.to_datetime(df["date"])
    return df


START, END = "2026-01-01", "2026-12-31"


def test_now_and_at_start():
    plays = make([
        ("2025-05-01", 1, 1),   # played before the start: never in the number
        ("2026-01-01", 2, 1),   # first play on the start date: in at_start, not now
        ("2026-12-31", 3, 1),   # first play on the end date
        ("2027-01-01", 4, 1),   # after the end date: still unplayed "now"
        ("2026-03-01", 9, 1),   # not owned
    ])
    mn = magic_number([1, 2, 3, 4, 5], plays, START, END)
    assert mn["at_start"] == [2, 3, 4, 5]
    assert mn["now"] == [4, 5]
    assert mn["played_since"] == [2, 3]


def test_no_plays_at_all():
    mn = magic_number([1, 2], make([]), START, END)
    assert mn["now"] == [1, 2] and mn["at_start"] == [1, 2] and mn["played_since"] == []


def test_no_owned_games():
    mn = magic_number([], make([("2026-01-01", 1, 1)]), START, END)
    assert mn == {"now": [], "at_start": [], "played_since": []}


@pytest.mark.parametrize("cp,at_start,now,target,done", [
    (MN_ZERO, 10, 0, 0, True), (MN_ZERO, 10, 1, 0, False),
    ("Easy (−25%)", 10, 7, 7, True), ("Easy (−25%)", 10, 8, 7, False),
    ("Normal (−50%)", 9, 4, 4, True), ("Normal (−50%)", 9, 5, 4, False),
    ("Hard (−75%)", 8, 2, 2, True), ("Hard (−75%)", 8, 3, 2, False),
])
def test_checkpoints(cp, at_start, now, target, done):
    r = magic_checkpoint(at_start, now, cp)
    assert (r["target"], r["done"]) == (target, done)


def test_fixed_and_reduction():
    r = magic_checkpoint(20, 15, MN_FIXED, fixed=5)
    assert r == {"target": 15, "done": True, "to_go": 0, "reduction_pct": 25.0}
    assert magic_checkpoint(3, 1, MN_FIXED, fixed=10)["target"] == 0


def test_start_at_zero():
    assert magic_checkpoint(0, 0, MN_ZERO)["reduction_pct"] is None


def test_unknown_checkpoint():
    with pytest.raises(ValueError):
        magic_checkpoint(1, 1, "Halfway")
