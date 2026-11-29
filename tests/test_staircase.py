import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import (  # noqa: E402
    SC_ANTITHETICAL, SC_CASUAL, SC_HARDCORE, SC_INTERMEDIATE,
    largest_staircase, staircase_progress, staircase_summary, staircase_total,
)


def make(rows):
    out = []
    for date, gid, n in rows:
        out += [(date, gid, f"G{gid}", False)] * n
    df = pd.DataFrame(out, columns=["date", "objectid", "game_name", "incomplete"])
    df["date"] = pd.to_datetime(df["date"])
    return df


START, END = "2026-01-01", "2026-12-31"


def by_step(p):
    return {int(r.step): (None if pd.isna(r.objectid) else int(r.objectid), int(r.plays)) for r in p.itertuples()}


def test_total():
    assert staircase_total(10) == 55 and staircase_total(1) == 1


def test_casual_puts_most_played_on_top_and_leaves_empty_bottom_steps():
    plays = make([("2026-02-01", 1, 1), ("2026-02-01", 2, 5), ("2026-02-01", 3, 2)])
    p = staircase_progress(plays, [1, 2, 3, 4], START, END, n=4, mode=SC_CASUAL)
    assert by_step(p) == {4: (2, 5), 3: (3, 2), 2: (1, 1), 1: (None, 0)}
    assert list(p["counted"]) == [4, 2, 1, 0]
    assert list(p["needed"]) == [0, 1, 1, 1]


def test_excess_plays_neither_hurt_nor_help():
    plays = make([("2026-02-01", 1, 50)])
    s = staircase_summary(staircase_progress(plays, [1], START, END, n=3), 3)
    assert s["counted"] == 3 and s["total"] == 6


def test_hardcore_uses_declared_games_only_and_reorders():
    plays = make([("2026-02-01", 1, 1), ("2026-02-01", 2, 3), ("2026-02-01", 9, 10)])
    p = staircase_progress(plays, [1, 2, 9], START, END, n=2, mode=SC_HARDCORE, declared=[1, 2])
    assert by_step(p) == {2: (2, 3), 1: (1, 1)}


def test_intermediate_counts_from_declaration_date():
    plays = make([("2026-01-10", 1, 2), ("2026-03-01", 1, 1), ("2026-01-10", 2, 2)])
    p = staircase_progress(plays, [], START, END, n=2, mode=SC_INTERMEDIATE, declared=[1, 2],
                           declared_dates={1: "2026-03-01"})
    # game 1 only counts the Mar 1 play (declared that day); game 2 counts from the start
    assert by_step(p) == {2: (2, 2), 1: (1, 1)}


def test_antithetical_keeps_given_steps():
    plays = make([("2026-02-01", 1, 9), ("2026-02-01", 2, 0)])
    p = staircase_progress(plays, [], START, END, n=3, mode=SC_ANTITHETICAL, steps={1: 1, 2: 3})
    assert by_step(p) == {3: (2, 0), 2: (None, 0), 1: (1, 9)}
    assert staircase_summary(p, 3)["counted"] == 1


def test_start_and_end_days_count():
    plays = make([("2025-12-31", 1, 1), ("2026-01-01", 1, 1), ("2026-12-31", 1, 1), ("2027-01-01", 1, 1)])
    p = staircase_progress(plays, [1], START, END, n=1)
    assert by_step(p) == {1: (1, 2)}


def test_zero_plays():
    p = staircase_progress(make([]), [1, 2], START, END, n=3)
    assert p["objectid"].isna().all()
    s = staircase_summary(p, 3)
    assert s == {"counted": 0, "total": 6, "to_go": 6, "pct": 0.0, "steps_full": 0, "complete": False}


def test_ties_use_objectid():
    plays = make([("2026-02-01", 7, 2), ("2026-02-01", 3, 2)])
    assert by_step(staircase_progress(plays, [7, 3], START, END, n=2)) == {2: (3, 2), 1: (7, 2)}


@pytest.mark.parametrize("counts,expected", [
    ([], 0), ([0, 0], 0), ([1], 1), ([5], 1), ([2, 1], 2), ([3, 2, 1], 3),
    ([3, 3, 3], 3), ([3, 1, 1], 2), ([10, 9, 8, 7, 6, 5, 4, 3, 2, 1], 10),
    ([10, 9, 8, 7, 6, 5, 4, 3, 2, 0], 9),
])
def test_largest_staircase(counts, expected):
    assert largest_staircase(counts) == expected


def test_unknown_mode():
    with pytest.raises(ValueError):
        staircase_progress(make([]), [], START, END, mode="Zen")
