"""T22 Families / Categories / Mechanics: placement and summary."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import fcm_challenge, fcm_summary, game_links, place_games  # noqa: E402


def plays(rows):
    df = pd.DataFrame(rows, columns=["date", "objectid"])
    df["date"] = pd.to_datetime(df["date"])
    return df


def test_game_links_first_frame_wins_and_skips_missing():
    a = pd.DataFrame({"objectid": [1, 1, 2], "categories": [("X", "Y"), ("X", "Y"), ()]})
    b = pd.DataFrame({"objectid": [1, 3], "categories": [("Z",), ("W", "")]})
    assert game_links(a, None, pd.DataFrame(), b, col="categories") == {1: ("X", "Y"), 2: (), 3: ("W",)}
    assert game_links(a, col="designers") == {}


def test_place_games_fewest_options_first():
    # item "Rare" has only game 1; "Common" has 1, 2, 3, 4. Greedy by item size
    # puts 1 in Rare, so Common gets 2, 3, 4 (cap 3).
    out = place_games({"Common": [1, 2, 3, 4], "Rare": [1]}, cap=3,
                      game_items={1: ("Common", "Rare"), 2: ("Common",), 3: ("Common",), 4: ("Common",)})
    assert out == {"Rare": [1], "Common": [2, 3, 4]}
    # cap 1: the less flexible game goes first
    out = place_games({"A": [1, 2]}, cap=1, game_items={1: ("A", "B"), 2: ("A",)})
    assert out == {"A": [2]}
    assert place_games({}) == {}


def test_fcm_challenge_places_each_game_once():
    scope = pd.DataFrame({"objectid": [1, 2, 3, 4], "name": ["Azul", "Brass", "Cascadia", "Dune"]})
    links = {1: ("Abstract", "Tiles"), 2: ("Economic",), 3: ("Tiles", "Animals"), 4: ("Economic", "SciFi")}
    p = plays([("2026-01-02", 1), ("2026-01-03", 3), ("2026-02-01", 4), ("2025-12-01", 2), ("2026-03-01", 99)])
    items = fcm_challenge(scope, links, p, "2026-01-01", "2026-12-31").set_index("item")
    placed = [g for lst in items["placed"] for g in lst]
    assert sorted(placed) == [1, 3, 4] and len(placed) == len(set(placed))
    assert items.loc["Economic", "played"] == [4] and items.loc["Economic", "options"] == [2]
    assert items.loc["Economic", "option_names"] == ["Brass"]
    s = fcm_summary(items.reset_index(), per_item=1)
    assert s == {"placed": 3, "filled": 3, "items": 5, "played": 3}


def test_fcm_cap_three():
    scope = pd.DataFrame({"objectid": [1, 2, 3, 4, 5], "name": list("ABCDE")})
    links = {g: ("Dice",) for g in range(1, 6)}
    p = plays([(f"2026-01-0{g}", g) for g in range(1, 6)])
    items = fcm_challenge(scope, links, p, "2026-01-01", "2026-12-31")
    assert items.iloc[0]["placed"] == [1, 2, 3] and items.iloc[0]["n_played"] == 5


def test_fcm_empty_cases():
    empty = fcm_challenge(pd.DataFrame(columns=["objectid", "name"]), {1: ("A",)}, plays([]))
    assert empty.empty and fcm_summary(empty)["placed"] == 0
    scope = pd.DataFrame({"objectid": [1], "name": ["A"]})
    assert fcm_challenge(scope, {}, plays([])).empty
    items = fcm_challenge(scope, {1: ("X",)}, plays([]))
    assert items.iloc[0]["n_placed"] == 0 and items.iloc[0]["options"] == [1]
    assert fcm_summary(items) == {"placed": 0, "filled": 0, "items": 1, "played": 0}


def test_drop_meta_families():
    from bgg_logic import drop_meta_families
    links = {1: ("Digital Implementations: Board Game Arena", "Animals: Birds", "Crowdfunding: Kickstarter"),
             2: ("Players: Games with Solitaire Rules",), 3: ()}
    assert drop_meta_families(links) == {1: ("Animals: Birds",), 2: (), 3: ()}
