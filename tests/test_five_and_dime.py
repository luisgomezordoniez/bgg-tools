import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import closest_to_targets, milestones_in_period, nth_play_dates  # noqa: E402


def make(rows):
    """rows: (date, objectid, count) → one row per play."""
    out = []
    for date, gid, n in rows:
        out += [(date, gid, f"G{gid}", False)] * n
    df = pd.DataFrame(out, columns=["date", "objectid", "game_name", "incomplete"])
    df["date"] = pd.to_datetime(df["date"])
    return df


START, END = "2026-01-01", "2026-12-31"


def row(m, gid):
    return m.set_index("objectid").loc[gid]


def test_reached_5_inside_period_with_date_of_fifth_play():
    plays = make([("2025-06-01", 1, 3), ("2026-02-01", 1, 1), ("2026-03-10", 1, 1), ("2026-04-01", 1, 1)])
    r = row(milestones_in_period(plays, [1], START, END), 1)
    assert (r.plays_before, r.plays_at_end) == (3, 6)
    assert r.reached_5 and not r.reached_10
    assert r.date_5 == pd.Timestamp("2026-03-10")
    assert pd.isna(r.date_10)


def test_already_at_target_before_start_does_not_count_again():
    plays = make([("2025-01-01", 1, 5), ("2026-05-01", 1, 2)])
    r = row(milestones_in_period(plays, [1], START, END), 1)
    assert r.plays_before == 5 and not r.reached_5
    assert r.next_target == 10 and r.to_go == 3


def test_play_on_start_date_counts_in_period():
    plays = make([("2025-12-31", 1, 4), ("2026-01-01", 1, 1)])
    r = row(milestones_in_period(plays, [1], START, END), 1)
    assert r.plays_before == 4 and r.reached_5
    assert r.date_5 == pd.Timestamp("2026-01-01")


def test_play_the_day_before_start_is_before():
    plays = make([("2025-12-31", 1, 5)])
    r = row(milestones_in_period(plays, [1], START, END), 1)
    assert r.plays_before == 5 and not r.reached_5


def test_play_on_end_date_counts_and_day_after_does_not():
    plays = make([("2026-12-31", 1, 5), ("2027-01-01", 2, 5)])
    m = milestones_in_period(plays, [1, 2], START, END)
    assert row(m, 1).reached_5
    assert not row(m, 2).reached_5 and row(m, 2).plays_at_end == 0


def test_both_targets_in_one_period():
    plays = make([("2026-03-01", 1, 10)])
    r = row(milestones_in_period(plays, [1], START, END), 1)
    assert r.reached_5 and r.reached_10
    assert pd.isna(r.next_target)


def test_zero_plays_and_unplayed_games():
    m = milestones_in_period(make([]), [7], START, END)
    r = row(m, 7)
    assert (r.plays_before, r.plays_at_end) == (0, 0)
    assert not r.reached_5 and r.next_target == 5 and r.to_go == 5


def test_no_start_means_lifetime():
    plays = make([("2010-01-01", 1, 5)])
    assert row(milestones_in_period(plays, [1], None, END), 1).reached_5


def test_incomplete_plays_can_be_left_out():
    plays = make([("2026-02-01", 1, 5)])
    plays.loc[0, "incomplete"] = True
    assert row(milestones_in_period(plays, [1], START, END), 1).reached_5
    assert not row(milestones_in_period(plays, [1], START, END, include_incomplete=False), 1).reached_5


def test_nth_play_dates_skips_games_below_n():
    plays = make([("2026-01-01", 1, 2), ("2026-02-01", 1, 1), ("2026-01-05", 2, 1)])
    d = nth_play_dates(plays, 3)
    assert list(d.index) == [1] and d[1] == pd.Timestamp("2026-02-01")


def test_closest_orders_by_plays_to_go_with_ties_by_plays():
    plays = make([("2026-01-01", 1, 4), ("2026-01-01", 2, 9), ("2026-01-01", 3, 3), ("2026-01-01", 4, 10)])
    m = milestones_in_period(plays, [1, 2, 3, 4], START, END)
    c = closest_to_targets(m)
    # games 1 (4→5) and 2 (9→10) both need 1; the one with more plays comes first
    assert list(c["objectid"]) == [2, 1, 3]
    assert 4 not in set(c["objectid"])  # already at 10


# ── T12: levels ───────────────────────────────────────────────────────────────
import pytest  # noqa: E402

from bgg_logic import FIVE_AND_DIME_LEVELS, five_and_dime_goal  # noqa: E402


@pytest.mark.parametrize("level,n5,n10,done", [
    ("Easy", 5, 0, True), ("Easy", 0, 5, True), ("Easy", 4, 4, False),
    ("Normal", 5, 5, True), ("Normal", 5, 4, False), ("Normal", 9, 0, False),
    ("Hard", 10, 0, True), ("Hard", 0, 10, True), ("Hard", 9, 9, False),
    ("Extreme", 10, 10, True), ("Extreme", 10, 9, False),
    ("Easy", 0, 0, False),
])
def test_preset_levels(level, n5, n10, done):
    assert five_and_dime_goal(level, n5, n10)["done"] is done


def test_needs_are_what_is_left():
    g = five_and_dime_goal("Normal", 3, 5)
    assert (g["need_5"], g["need_10"]) == (2, 0)
    assert "5 games to 5 plays and 5 games to 10 plays" == g["goal"]


def test_custom_level_or_and():
    assert five_and_dime_goal("Custom", 3, 0, custom_count=3, custom_mode="or")["done"]
    assert not five_and_dime_goal("Custom", 3, 0, custom_count=3, custom_mode="and")["done"]


def test_obsessed_custom_count_only_counts_fives():
    assert not five_and_dime_goal("Obsessed", 19, 50, custom_count=20)["done"]
    assert five_and_dime_goal("Obsessed", 20, 0, custom_count=20)["done"]


def test_obsessed_all_played_games():
    g = five_and_dime_goal("Obsessed", 0, 0, all_played=(40, 42))
    assert not g["done"] and g["need_5"] == 2
    assert five_and_dime_goal("Obsessed", 0, 0, all_played=(0, 0))["done"]  # nothing played yet


def test_unknown_level_raises():
    with pytest.raises(ValueError):
        five_and_dime_goal("Legendary", 1, 1)


def test_levels_table_matches_spec():
    assert FIVE_AND_DIME_LEVELS == {"Easy": (5, "or"), "Normal": (5, "and"),
                                    "Hard": (10, "or"), "Extreme": (10, "and")}
