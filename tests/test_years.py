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


EXAMPLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "docs", "examples", "through_the_years_2026.txt")


def test_through_the_years_post_matches_example():
    from bgg_logic import build_through_the_years_post
    raw = open(EXAMPLE, encoding="utf-8").read().strip("\n").split("\n")
    lines = [ln for ln in raw[1:] if not ln.startswith("[listitem=")]  # drop the Claude note
    while lines[0] == "":
        lines.pop(0)
    while lines[-1] == "":
        lines.pop()
    ex = "\n".join(lines) + "\n"
    rows = [ln for ln in lines if ln.startswith(":star:")]
    games, ps = [], []
    for i, ln in enumerate(rows):
        year = int(ln.split()[1].rstrip(":"))
        gid = int(ln.split("[thing=")[1].split("]")[0])
        games.append((gid, f"G{gid}", year))
        ps.append((pd.Timestamp("2026-01-01") + pd.Timedelta(days=i), gid))
    g = pd.DataFrame(games, columns=["objectid", "name", "year_int"])
    tty = through_the_years(g, plays(ps), 1995, 2026, "2026-01-01", "2026-12-31")
    ours = build_through_the_years_post(tty)
    # Hand-made differences: "31/31" for the 32 years listed (1995–2026), a blank
    # line after 1995 and "1998:" with a colon.
    fixed = ex.replace("31/31", "32/32").replace("[/thing]\n\n:star: 1996", "[/thing]\n:star: 1996").replace("1998: [thing", "1998 [thing")
    assert ours == fixed


def test_through_the_years_post_missing_years():
    from bgg_logic import build_through_the_years_post
    tty = through_the_years(GAMES, P, 1997, 1999, "2026-01-01", "2026-12-31", owned_ids=[2])
    assert build_through_the_years_post(tty, intro="Hi") == (
        "Hi\n\n[b]Progress: 1/3[/b]\n\n"
        ":nostar: 1997 [i]Tigris[/i]\n:nostar: 1998\n:star: 1999 [thing=1][/thing]\n"
    )
