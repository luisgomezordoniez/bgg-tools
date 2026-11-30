"""T24 Through the Years and T25 Old but Good."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import old_but_good, through_the_years  # noqa: E402

GAMES = pd.DataFrame({
    "objectid": [1, 2, 3, 4, 5, 6],
    "name": ["Ra", "Tigris", "Azul", "Brass", "Promo", "No year"],
    "year_int": [1999, 1997, 2017, 2018, 2018, None],
})


def plays(rows, exp=()):
    df = pd.DataFrame(rows, columns=["date", "objectid"])
    df["date"] = pd.to_datetime(df["date"])
    df["is_expansion"] = df["objectid"].isin(exp)
    return df


P = plays([("2026-02-01", 1), ("2026-01-05", 3), ("2025-12-31", 2), ("2026-03-01", 5), ("2026-04-01", 6)], exp=(5,))


def test_through_the_years_every_year_listed():
    tty = through_the_years(GAMES, P, 1997, 2018, "2026-01-01", "2026-12-31", owned_ids=[2, 4])
    assert list(tty["year"]) == list(range(1997, 2019))
    by = tty.set_index("year")
    assert by.loc[1999, "played"] == [1] and by.loc[1999, "covered"]
    assert by.loc[1997, "played"] == [] and by.loc[1997, "candidates"] == [2]
    assert by.loc[2018, "played"] == [5] and by.loc[2018, "candidates"] == [4]
    assert by.loc[2017, "played_names"] == ["Azul"]
    assert int(tty["covered"].sum()) == 3


def test_through_the_years_without_expansions_and_empty():
    tty = through_the_years(GAMES, P, 2018, 2018, "2026-01-01", "2026-12-31", include_expansions=False)
    assert tty.iloc[0]["played"] == []
    empty = through_the_years(GAMES.iloc[0:0], plays([]), 2000, 2001)
    assert len(empty) == 2 and not empty["covered"].any()
    assert through_the_years(GAMES, None, 1999, 1999).iloc[0]["played"] == []


def test_old_but_good():
    out = old_but_good(GAMES, P, 2000, "2026-01-01", "2026-12-31", owned_ids=[1, 2])
    assert list(out["played"]["name"]) == ["Ra"] and out["played"]["plays"].tolist() == [1]
    assert out["played"]["year"].tolist() == [1999]
    assert list(out["unplayed_owned"]["name"]) == ["Tigris"]
    later = old_but_good(GAMES, P, 2019, "2026-01-01", "2026-12-31")
    assert list(later["played"]["name"]) == ["Azul", "Ra", "Promo"]


def test_old_but_good_empty():
    out = old_but_good(GAMES, plays([]), 2000, "2026-01-01", "2026-12-31", owned_ids=[2])
    assert out["played"].empty and list(out["unplayed_owned"]["objectid"]) == [2]
    out = old_but_good(GAMES.iloc[0:0], None, 2000)
    assert out["played"].empty and out["unplayed_owned"].empty
