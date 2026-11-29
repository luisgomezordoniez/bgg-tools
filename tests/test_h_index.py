import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import counts_at, h_index, h_index_plan  # noqa: E402


@pytest.mark.parametrize("counts,h", [
    ([23, 21, 18, 9, 3], 4), ([], 0), ([0, 0], 0), ([1], 1), ([5, 5, 5], 3),
    ([3, 3, 3, 3], 3), ([10, 1, 1], 1), ([2, 2], 2), ([4, 4, 4, 4, 4], 4),
])
def test_h_index(counts, h):
    assert h_index(counts) == h


def test_plan_takes_the_most_played_games():
    counts = pd.Series({1: 23, 2: 21, 3: 18, 4: 9, 5: 3, 6: 0})
    plan = h_index_plan(counts, 5)
    assert list(plan["objectid"]) == [1, 2, 3, 4, 5]
    assert list(plan["needed"]) == [0, 0, 0, 0, 2]
    assert int(plan["needed"].sum()) == 2


def test_plan_ties_and_unplayed_games():
    counts = pd.Series({9: 1, 4: 1, 7: 0})
    plan = h_index_plan(counts, 3)
    assert list(plan["objectid"]) == [4, 9, 7]
    assert list(plan["needed"]) == [2, 2, 3]


def test_plan_not_enough_games():
    assert len(h_index_plan(pd.Series({1: 5}), 3)) == 1


def test_h_at_start_uses_plays_before_the_start_day():
    df = pd.DataFrame({
        "date": pd.to_datetime(["2025-12-31", "2026-01-01", "2026-01-01"]),
        "objectid": [1, 1, 2],
    })
    before = counts_at(df, pd.Timestamp("2026-01-01") - pd.Timedelta(days=1))
    assert h_index(before) == 1
    assert h_index(counts_at(df, "2026-01-01")) == 1  # (2, 1) → h = 1
    assert h_index(counts_at(df)) == 1
