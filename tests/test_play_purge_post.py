"""Play Purge: the list by last-play year and the BGG post."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import build_play_purge_post, default_challenge_year, play_purge_list, purge_cutoff  # noqa: E402


def test_default_challenge_year():
    assert default_challenge_year("2026-12-01") == 2027
    assert default_challenge_year("2026-12-31") == 2027
    assert default_challenge_year("2026-11-30") == 2026
    assert default_challenge_year("2027-01-01") == 2027
    assert default_challenge_year() in (pd.Timestamp.today().year, pd.Timestamp.today().year + 1)


def test_purge_cutoff_relative_to_challenge_year():
    # last play <= Dec 31 of (challenge year - N - 1)
    assert purge_cutoff(1, 2027) == pd.Timestamp("2025-12-31")
    assert purge_cutoff(3, 2027) == pd.Timestamp("2023-12-31")

EXAMPLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "docs", "examples", "play_purge_2026.txt")


def plays(rows):
    df = pd.DataFrame(rows, columns=["date", "objectid"])
    df["date"] = pd.to_datetime(df["date"])
    return df


GAMES = pd.DataFrame({"objectid": [1, 2, 3, 4], "name": ["Azul", "Brass", "Cascadia", "Dune"]})


def test_list_and_post():
    p = plays([("2023-05-01", 1), ("2026-02-01", 1), ("2024-03-01", 2), ("2025-06-01", 3), ("2021-01-01", 3)])
    lst = play_purge_list(GAMES, p, "2024-12-31", "2026-01-01", "2026-12-31")
    assert list(lst["name"]) == ["Dune", "Azul", "Brass"]  # Cascadia was played in 2025
    assert lst["played"].tolist() == [False, True, False]
    assert build_play_purge_post(lst, 2, intro="Hi") == (
        "Hi\n\n[b][i]Progress: 1/2[/i][/b]\n\n"
        "[b]Never played[/b]\n:nostar:\tDune\n\n"
        "[b]2023[/b]\n:star:\tAzul\n\n"
        "[b]2024[/b]\n:nostar:\tBrass\n"
    )


def test_list_empty():
    assert play_purge_list(GAMES.iloc[0:0], plays([]), "2024-12-31").empty
    lst = play_purge_list(GAMES, plays([]), "2024-12-31", "2026-01-01", "2026-12-31")
    assert len(lst) == 4 and not lst["played"].any()
    assert build_play_purge_post(lst.iloc[0:0], 0) == "[b][i]Progress: 0/0[/i][/b]\n"


def test_post_matches_example():
    raw = open(EXAMPLE, encoding="utf-8").read().strip("\n").split("\n")
    lines = raw[1:]  # drop the "comment to claude" line
    while lines[0] == "":
        lines.pop(0)
    games, ps, expected, year = [], [], [], None
    for i, ln in enumerate(lines):
        if ln.startswith("[b]20"):
            year = int(ln[3:7])
        if ln.startswith((":star:\t", ":nostar:\t")):
            mark, name = ln.split("\t", 1)
            name = name.split(" [b]")[0]  # the Keep / Purge notes are written by hand
            gid = len(games) + 1
            games.append((gid, name))
            ps.append((pd.Timestamp(f"{year}-01-01") + pd.Timedelta(days=i), gid))
            if mark == ":star:":
                ps.append((pd.Timestamp("2026-03-01"), gid))
            ln = f"{mark}\t{name}"
        expected.append(ln)
    lst = play_purge_list(pd.DataFrame(games, columns=["objectid", "name"]), plays(ps),
                          "2024-12-31", "2026-01-01", "2026-12-31")
    ours = build_play_purge_post(lst, 71, intro=lines[0])
    assert ours == "\n".join(expected) + "\n"


def test_purge_cutoff_and_since_text():
    from bgg_logic import purge_cutoff, purge_since_text
    assert purge_cutoff(1, 2026) == pd.Timestamp("2024-12-31")
    assert purge_cutoff(3, 2026) == pd.Timestamp("2022-12-31")
    assert purge_since_text("2024-12-31", 2026) == "didn't play in 2025"
    assert purge_since_text("2022-12-31", 2026) == "didn't play in 2023–2025"
    assert purge_since_text("2024-06-30", 2026) == "haven't played since 2024-06-30"
    assert purge_since_text("2025-12-31", 2026) == "haven't played since 2025-12-31"
