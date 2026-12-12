"""Tier list: sources, filters, board merge, share links and text exports (tierlist.py)."""
import os
import sys
import xml.etree.ElementTree as ET

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tierlist as tl  # noqa: E402
from bgg_api import parse_user  # noqa: E402


def plays_df(rows):
    df = pd.DataFrame(rows, columns=["date", "objectid"])
    df["date"] = pd.to_datetime(df["date"])
    df["game_name"] = df["objectid"].map(lambda i: f"G{i}")
    df["incomplete"] = False
    df["is_expansion"] = False
    return df


PLAYS = plays_df([
    ("2025-12-20", 1), ("2026-03-01", 1),      # 1: first played before the range, replayed in it
    ("2026-02-01", 2), ("2026-02-05", 2),      # 2: first played in the range
    ("2026-06-30", 3),                         # 3: on the last day
    ("2026-01-01", 4),                         # 4: on the first day
    ("2026-07-01", 5),                         # 5: the day after
    ("2026-02-10", 6),                         # 6: played, not in the collection
])


def test_first_played_between_replays_excluded():
    got = tl.first_played_between(PLAYS, "2026-01-01", "2026-06-30")
    assert got == {2, 3, 4, 6}
    assert 1 not in got  # replay inside the range doesn't make it a first play
    assert tl.first_played_between(PLAYS, "2026-01-01", None) == {2, 3, 4, 5, 6}
    assert tl.first_played_between(None, "2026-01-01", "2026-12-31") == set()
    assert tl.first_played_between(PLAYS.iloc[0:0], "2026-01-01", "2026-12-31") == set()


def test_first_played_counts_incomplete_and_times():
    p = PLAYS.copy()
    p.loc[0, "incomplete"] = True  # still a logged play: 1 stays first played in 2025
    p.loc[len(p)] = [pd.Timestamp("2026-06-30 21:00"), 7, "G7", False, False]
    got = tl.first_played_between(p, "2026-01-01", "2026-06-30")
    assert 1 not in got and 7 in got


def collection():
    return pd.DataFrame({
        "objectid": [1, 2, 3, 4, 5], "name": ["Ra", "Azul", "Brass", "Catan", "Dune"],
        "year": ["1999", "2017", "2018", "1995", "2019"], "year_int": [1999, 2017, 2018, 1995, 2019],
        "rank": [250, 80, 1, None, 30], "own": [True, True, False, True, False],
        "thumbnail": ["", "a.jpg", "", "", ""], "numplays": 0,
    })


def expansions():
    return pd.DataFrame({"objectid": [9], "name": ["Azul: Glazed"], "year": ["2018"], "year_int": [2018],
                         "rank": [None], "own": [True], "thumbnail": [""]})


def details():
    rows = [(1, "Ra", "boardgame", 1999, ["Reiner Knizia"]), (2, "Azul", "boardgame", 2017, ["Michael Kiesling"]),
            (3, "Brass: Birmingham", "boardgame", 2018, ["Martin Wallace", "Gavan Brown"]),
            (6, "Lost Cities", "boardgame", 1999, ["Reiner Knizia"]),
            (9, "Azul: Glazed", "boardgameexpansion", 2018, ["Michael Kiesling"])]
    return pd.DataFrame([{"objectid": i, "name": n, "type": t, "year_int": y, "rank": None,
                          "thumbnail": f"t{i}.jpg", "designers": tuple(d)} for i, n, t, y, d in rows])


@pytest.fixture
def pool():
    return tl.game_pool(collection(), expansions(), PLAYS, details())


def test_game_pool(pool):
    by = pool.set_index("objectid")
    assert set(by.index) == {1, 2, 3, 4, 5, 6, 9}
    assert by.loc[3, "name"] == "Brass: Birmingham"  # /thing name wins
    assert by.loc[4, "name"] == "Catan" and by.loc[4, "designers"] == ()
    assert by.loc[6, "in_collection"] == False and by.loc[6, "name"] == "Lost Cities"  # noqa: E712
    assert by.loc[9, "is_expansion"] and not by.loc[1, "is_expansion"]
    assert by.loc[1, "plays"] == 2 and by.loc[1, "first_play"] == pd.Timestamp("2025-12-20")
    assert by.loc[1, "last_play"] == pd.Timestamp("2026-03-01") and by.loc[4, "plays"] == 1
    assert by.loc[2, "thumbnail"] == "t2.jpg"
    assert tl.game_pool(None, None, None, None).empty


def ids(df):
    return set(df["objectid"])


def test_user_sources(pool):
    assert ids(tl.user_source(pool, tl.SRC_COLLECTION)) == {1, 2, 3, 4, 5, 9}
    assert ids(tl.user_source(pool, tl.SRC_OWNED)) == {1, 2, 4, 9}
    assert ids(tl.user_source(pool, tl.SRC_PLAYED)) == {1, 2, 3, 4, 5, 6}
    assert ids(tl.user_source(pool, tl.SRC_FIRST, PLAYS, "2026-01-01", "2026-06-30")) == {2, 3, 4, 6}
    with pytest.raises(ValueError):
        tl.user_source(pool, tl.SRC_TOP)


def test_filters(pool):
    coll = tl.user_source(pool, tl.SRC_COLLECTION)
    assert 9 not in ids(tl.filter_games(coll))
    assert 9 in ids(tl.filter_games(coll, include_expansions=True))
    assert ids(tl.filter_games(coll, min_plays=2)) == {1, 2}
    assert ids(tl.filter_games(coll, years=(2000, None))) == {2, 3, 5}
    assert ids(tl.filter_games(coll, years=(None, 1999))) == {1, 4}
    assert ids(tl.filter_games(coll, years=(2017, 2018))) == {2, 3}
    assert ids(tl.filter_games(pool, designers=["Reiner Knizia"])) == {1, 6}
    assert ids(tl.filter_games(pool, include_expansions=True, designers=["Michael Kiesling", "Gavan Brown"])) == {2, 3, 9}
    assert ids(tl.filter_games(pool, min_plays=1, years=(1990, 2000), designers=["Reiner Knizia"])) == {1, 6}


def test_designer_options(pool):
    opts = tl.designer_options(pool)
    assert opts[:2] == ["Michael Kiesling", "Reiner Knizia"]  # 2 games each, then by name
    assert set(opts) == {"Michael Kiesling", "Reiner Knizia", "Martin Wallace", "Gavan Brown"}


RANKS_CSV = "ID,Rank,Name,Year\n10,3,C,2019\n11,1,A,2018\n12,2,\"B, the game\",2019\n13,4,D,\n14,5,E,2017\n"


def test_ranks_sources():
    import io
    ranks = tl.read_ranks_table(io.StringIO(RANKS_CSV))
    assert ranks["objectid"].tolist() == [11, 12, 10, 13, 14] and ranks.loc[1, "name"] == "B, the game"
    assert tl.top_n(ranks, 2)["objectid"].tolist() == [11, 12]
    assert tl.by_year(ranks, 2019, n=10)["objectid"].tolist() == [12, 10]
    assert tl.by_year(ranks, 2019, 2017, n=2)["objectid"].tolist() == [11, 12]
    assert 13 not in ids(tl.by_year(ranks, 1900, 2100, n=10))  # no year → never in a year list


def test_merge_board_keeps_placements():
    b = tl.default_board([1, 2, 3], "My games")
    b["tiers"][0]["items"] = [2]
    b["tiers"][3]["items"] = [3]
    b["pool"] = [1]
    m = tl.merge_board(b, [3, 1, 4, 2, 5])
    assert m["tiers"][0]["items"] == [2] and m["tiers"][3]["items"] == [3]
    assert m["pool"] == [1, 4, 5] and m["title"] == "My games"
    m2 = tl.merge_board(m, [2, 4])  # 1, 3, 5 left the source
    assert m2["tiers"][3]["items"] == [] and m2["pool"] == [4] and m2["tiers"][0]["items"] == [2]
    m2["removed"] = [4]
    m2["pool"] = []
    m3 = tl.merge_board(m2, [2, 4, 6])  # a game taken off the list stays off; 6 is new
    assert m3["removed"] == [4] and m3["pool"] == [6]
    assert tl.merge_board(m3, [2, 6])["removed"] == []  # gone from the source: gone from removed too
    fresh = tl.merge_board(None, [7, 8], "T")
    assert fresh["pool"] == [7, 8] and [t["name"] for t in fresh["tiers"]] == ["S", "A", "B", "C", "D", "F"]


def test_clean_board():
    with pytest.raises(ValueError):
        tl.clean_board({"pool": []})
    b = tl.clean_board({"title": "x" * 200, "tiers": [
        {"name": "S" * 99, "color": "red", "items": [1, "2", 2, "junk", -3]},
        {"name": "A", "color": "#ABCDEF", "items": [1, 3]}, "junk"], "pool": [3, 4]})
    assert len(b["title"]) == tl.MAX_TITLE and len(b["tiers"][0]["name"]) == tl.MAX_NAME
    assert b["tiers"][0] == {"name": "S" * 40, "color": "#d3d9e1", "items": [1, 2]}
    assert b["tiers"][1] == {"name": "A", "color": "#abcdef", "items": [3]} and b["pool"] == [4]
    assert b["removed"] == []
    assert tl.clean_board({"tiers": [], "pool": [1], "removed": [1, 2]})["removed"] == [2]


def test_share_round_trip():
    b = tl.default_board([], "Top games — 2026 ★")
    b["tiers"][0]["items"] = [224517, 12]
    b["tiers"][2]["items"] = [42]
    b["tiers"].append({"name": "Never again", "color": "#123abc", "items": [9999999]})
    b["pool"] = [5, 6]
    code = tl.encode_share(b)
    assert all(c.isalnum() or c in "-_" for c in code)
    back = tl.decode_share(code)
    assert back["title"] == b["title"] and back["pool"] == []
    assert back["tiers"] == b["tiers"]


def test_share_link_length_for_100_games():
    b = tl.default_board()
    for k, i in enumerate(range(100000, 100100)):
        b["tiers"][k % 6]["items"].append(i)
    assert len(tl.encode_share(b)) < 1500


@pytest.mark.parametrize("bad", ["", "abc", "!!!!", tl.encode_share(tl.default_board())[:-6]])
def test_share_damaged(bad):
    with pytest.raises(ValueError):
        tl.decode_share(bad)


def test_share_newer_version():
    import base64, json, zlib  # noqa: E401
    raw = json.dumps({"v": 99, "t": "", "r": []}).encode()
    code = base64.urlsafe_b64encode(zlib.compress(raw)).decode().rstrip("=")
    with pytest.raises(ValueError, match="newer"):
        tl.decode_share(code)


def test_text_exports():
    b = tl.default_board([], "Best of 2026")
    b["tiers"] = b["tiers"][:2]
    b["tiers"][0]["items"] = [12, 42]
    names = {12: "Ra", 42: "Tigris & Euphrates"}
    assert tl.board_text(b, names) == "Best of 2026\nS: Ra, Tigris & Euphrates\nA: "
    post = tl.board_bbcode(b, names)
    assert post.splitlines()[0] == "[b]Best of 2026[/b]"
    assert "[bgcolor=#ff7f7f][color=#20242c] S [/color][/bgcolor][/b] [thing=12][/thing], [thing=42][/thing]" in post
    assert post.endswith("[i]none[/i]")
    assert "Ra, Tigris & Euphrates" in tl.board_bbcode(b, names, links=False)
    assert "Game 7" in tl.board_text({"title": "", "tiers": [{"name": "S", "color": "#ffffff", "items": [7]}]}, {})


def test_label_ink():
    for _, c in tl.DEFAULT_TIERS:
        assert tl.label_ink(c) == "#20242c"
    assert tl.label_ink("#1f3a5f") == "#ffffff" and tl.label_ink("bad") == "#20242c"


def test_parse_user():
    assert parse_user(ET.fromstring('<user id="123" name="alice"><firstname value="A"/></user>')) == \
        {"id": 123, "name": "alice"}
    assert parse_user(ET.fromstring('<user id="" name=""/>')) is None
    assert parse_user(None) is None
    assert parse_user(ET.fromstring("<error/>")) is None
