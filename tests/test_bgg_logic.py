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


# ── games_in_scope ────────────────────────────────────────────────────────────
from bgg_logic import SCOPES, apply_exclusions, games_in_scope  # noqa: E402


@pytest.fixture
def coll():
    return pd.DataFrame({
        "objectid": [1, 2, 4, 5],
        "name": ["Azul", "Brass", "Dixit", "Everdell"],
        "own": [True, True, False, False],
        "rating": [8.0, None, 7.0, None],
        "rank": [50, 10, 200, None],
    })


def test_scope_owned(coll, plays):
    assert games_in_scope(coll, plays, "Owned only")["objectid"].tolist() == [1, 2]


def test_scope_collection(coll, plays):
    assert games_in_scope(coll, plays, "All in collection")["objectid"].tolist() == [1, 2, 4, 5]


def test_scope_rated(coll, plays):
    assert games_in_scope(coll, plays, "All rated games")["objectid"].tolist() == [1, 4]


def test_scope_played_includes_games_outside_collection(coll, plays):
    out = games_in_scope(coll, plays, "All played games").set_index("objectid")
    assert sorted(out.index) == [1, 2, 3]
    assert out.loc[3, "name"] == "Cascadia"      # not in the collection
    assert out.loc[1, "name"] == "Azul"
    assert out.loc[2, "rank"] == 10              # collection columns kept


def test_scope_played_without_plays(coll):
    assert games_in_scope(coll, None, "All played games").empty


def test_scope_unknown(coll, plays):
    with pytest.raises(ValueError):
        games_in_scope(coll, plays, "Everything")
    assert len(SCOPES) == 4


def test_exclusions(coll):
    assert apply_exclusions(coll, [2, 5])["objectid"].tolist() == [1, 4]
    assert len(apply_exclusions(coll, [])) == 4


# ── filter_by_play_count ──────────────────────────────────────────────────────
from bgg_logic import filter_by_play_count  # noqa: E402


@pytest.fixture
def games():
    return pd.DataFrame({"objectid": [1, 2, 3, 4, 5], "name": list("ABCDE")})


@pytest.fixture
def lifetime():
    # game 5 has no plays (absent from the counts)
    return pd.Series({1: 1, 2: 4, 3: 5, 4: 12})


def ids(df):
    return df["objectid"].tolist()


def test_play_count_defaults_keep_everything(games, lifetime):
    out = filter_by_play_count(games, lifetime)
    assert ids(out) == [1, 2, 3, 4, 5]
    assert out.set_index("objectid")["lifetime_plays"].to_dict() == {1: 1, 2: 4, 3: 5, 4: 12, 5: 0}


def test_play_count_under_five(games, lifetime):
    # "under 5" = max 4 plays, unplayed included
    assert ids(filter_by_play_count(games, lifetime, max_plays=4)) == [1, 2, 5]


def test_play_count_under_ten_played_only(games, lifetime):
    assert ids(filter_by_play_count(games, lifetime, max_plays=9, include_unplayed=False)) == [1, 2, 3]


def test_play_count_bounds_are_inclusive(games, lifetime):
    assert ids(filter_by_play_count(games, lifetime, min_plays=4, max_plays=5, include_unplayed=False)) == [2, 3]


def test_play_count_min_without_max(games, lifetime):
    assert ids(filter_by_play_count(games, lifetime, min_plays=5, include_unplayed=False)) == [3, 4]


def test_play_count_min_one_leaves_unplayed_out(games, lifetime):
    # A minimum of 1+ means played games only, even with Include unplayed on
    assert ids(filter_by_play_count(games, lifetime, min_plays=5)) == [3, 4]
    assert ids(filter_by_play_count(games, lifetime, min_plays=1)) == [1, 2, 3, 4]
    # and excluding them drops them even when min is 0
    assert ids(filter_by_play_count(games, lifetime, min_plays=0, include_unplayed=False)) == [1, 2, 3, 4]


def test_play_count_only_unplayed(games, lifetime):
    assert ids(filter_by_play_count(games, lifetime, max_plays=0)) == [5]


def test_play_count_with_counts_at(games, plays):
    # Works straight off counts_at(); games 4 and 5 have no plays in the fixture
    out = filter_by_play_count(games, counts_at(plays), min_plays=2, include_unplayed=False)
    assert ids(out) == [1, 2, 3]


def test_play_count_empty_counts(games):
    assert ids(filter_by_play_count(games, pd.Series(dtype="int64"), include_unplayed=False)) == []
    assert ids(filter_by_play_count(games, None)) == [1, 2, 3, 4, 5]


def test_play_count_does_not_modify_input(games, lifetime):
    before = games.copy()
    filter_by_play_count(games, lifetime, max_plays=4)
    pd.testing.assert_frame_equal(games, before)



# ── plays_problem (Challenges guard) ──────────────────────────────────────────
from bgg_logic import NO_PLAYS_MESSAGE, NOT_LOADED_MESSAGE, plays_problem  # noqa: E402


def test_plays_problem_cases(plays):
    assert plays_problem(None) == ("warning", NOT_LOADED_MESSAGE)
    assert plays_problem(plays.iloc[0:0]) == ("info", NO_PLAYS_MESSAGE)
    assert NO_PLAYS_MESSAGE == "No plays logged on BGG for this user."
    assert plays_problem(plays) is None
    level, msg = plays_problem(None, error="BGG didn't answer")
    assert level == "warning" and "didn't load" in msg
