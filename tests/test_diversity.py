import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import (  # noqa: E402
    DIV_ALL, DIV_DUSTY, DIV_NTM, DIV_NTM_OR_DUSTY, DIV_OWNED,
    cumulative_distinct, diversity_filter, diversity_games, diversity_levels,
)


def make(rows):
    out = []
    for date, gid, n, *exp in rows:
        out += [(date, gid, f"G{gid}", False, bool(exp and exp[0]))] * n
    df = pd.DataFrame(out, columns=["date", "objectid", "game_name", "incomplete", "is_expansion"])
    df["date"] = pd.to_datetime(df["date"])
    return df


START, END = "2026-01-01", "2026-12-31"


def row(g, gid):
    return g.set_index("objectid").loc[gid]


PLAYS = make([
    ("2026-01-01", 1, 2),            # NTM, first play on the start date
    ("2025-06-01", 2, 1), ("2026-03-01", 2, 1),   # played last year: neither tag
    ("2022-12-31", 3, 1), ("2026-04-01", 3, 1),   # last play > 3 years before: dusty
    ("2023-01-01", 4, 1), ("2026-05-01", 4, 1),   # exactly 3 years before: not dusty
    ("2026-12-31", 5, 1),            # on the end date: counts
    ("2027-01-01", 6, 1),            # after the end: doesn't count
    ("2026-02-01", 7, 3, True),      # expansion play
])


def test_distinct_games_and_tags():
    g = diversity_games(PLAYS, START, END, owned_ids=[2, 5])
    assert list(g["objectid"]) == [1, 2, 3, 4, 5]
    assert row(g, 1).ntm and not row(g, 1).dusty and row(g, 1).plays == 2
    assert not row(g, 2).ntm and not row(g, 2).dusty and row(g, 2).owned
    assert row(g, 3).dusty and not row(g, 3).ntm
    assert not row(g, 4).dusty
    assert row(g, 5).ntm and row(g, 5).owned
    assert row(g, 1).first_play == pd.Timestamp("2026-01-01")


def test_expansions_left_out_by_default():
    assert 7 not in set(diversity_games(PLAYS, START, END)["objectid"])
    assert 7 in set(diversity_games(PLAYS, START, END, include_expansions=True)["objectid"])


def test_restrictions():
    g = diversity_games(PLAYS, START, END, owned_ids=[2, 5])
    assert list(diversity_filter(g, DIV_ALL)["objectid"]) == [1, 2, 3, 4, 5]
    assert list(diversity_filter(g, DIV_OWNED)["objectid"]) == [2, 5]
    assert list(diversity_filter(g, DIV_NTM)["objectid"]) == [1, 5]
    assert list(diversity_filter(g, DIV_DUSTY)["objectid"]) == [3]
    assert list(diversity_filter(g, DIV_NTM_OR_DUSTY)["objectid"]) == [1, 3, 5]
    with pytest.raises(ValueError):
        diversity_filter(g, "Shiny only")


def test_cumulative_counts_each_game_once():
    g = diversity_games(PLAYS, START, END)
    c = cumulative_distinct(g)
    assert list(c["distinct"]) == [1, 2, 3, 4, 5]
    assert c["date"].iloc[0] == pd.Timestamp("2026-01-01")


def test_two_games_first_played_same_day():
    g = diversity_games(make([("2026-02-01", 1, 1), ("2026-02-01", 2, 1)]), START, END)
    c = cumulative_distinct(g)
    assert list(c["distinct"]) == [2]


def test_zero_plays():
    g = diversity_games(make([]), START, END)
    assert g.empty and cumulative_distinct(g).empty


def test_levels():
    lv = diversity_levels(40)
    assert lv["Easy"] == 43 and lv["Normal"] == 100 and lv["Obsessed"] == 250
