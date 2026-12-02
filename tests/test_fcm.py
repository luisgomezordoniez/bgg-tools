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


def test_place_games_basic():
    out = place_games({"Common": [1, 2, 3, 4], "Rare": [1]}, cap=3)
    assert out == {"Rare": [1], "Common": [2, 3, 4]}
    assert sum(map(len, place_games({"A": [1, 2]}, cap=1).values())) == 1
    assert place_games({}) == {}


def test_place_games_beats_fewest_options_first():
    # The old fewest-options-first fill put game 2 in A and game 1 in B, leaving C
    # with nothing: 2 placed. A maximum matching places all 3.
    out = place_games({"C": [1, 2], "B": [1, 3], "A": [2, 3]}, cap=1)
    assert sorted(g for gs in out.values() for g in gs) == [1, 2, 3]
    # earlier games (order) are placed first when not every game fits
    out = place_games({"X": [1, 2]}, cap=1, order={2: 0, 1: 1})
    assert out == {"X": [2]}


def _max_flow(items, cap):
    """Reference maximum placement (Edmonds–Karp on source → games → items → sink)."""
    from collections import deque
    games = sorted({g for gs in items.values() for g in gs})
    S, T = "S", "T"
    graph = {}

    def add(u, v, c):
        graph.setdefault(u, {})[v] = graph.get(u, {}).get(v, 0) + c
        graph.setdefault(v, {}).setdefault(u, 0)
    for g in games:
        add(S, ("g", g), 1)
    for i, gs in items.items():
        add(("i", i), T, cap)
        for g in gs:
            add(("g", g), ("i", i), 1)
    flow = 0
    while True:
        prev = {S: None}
        q = deque([S])
        while q and T not in prev:
            u = q.popleft()
            for v, c in graph.get(u, {}).items():
                if c > 0 and v not in prev:
                    prev[v] = u
                    q.append(v)
        if T not in prev:
            return flow
        v = T
        while prev[v] is not None:
            u = prev[v]
            graph[u][v] -= 1
            graph[v][u] += 1
            v = u
        flow += 1


def test_place_games_is_maximum_on_random_cases():
    import random
    rng = random.Random(7)
    for _ in range(300):
        n_games, n_items, cap = rng.randint(1, 25), rng.randint(1, 12), rng.randint(1, 3)
        items = {}
        for g in range(1, n_games + 1):
            for i in rng.sample(range(n_items), rng.randint(1, min(4, n_items))):
                items.setdefault(f"I{i}", []).append(g)
        out = place_games(items, cap=cap)
        placed = [g for gs in out.values() for g in gs]
        assert len(placed) == len(set(placed))  # each game once
        assert all(len(gs) <= cap for gs in out.values())
        assert all(g in items[i] for i, gs in out.items() for g in gs)
        assert len(placed) == _max_flow(items, cap)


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


def test_place_games_ties_go_to_the_item_with_fewest_owned_games():
    # one game, two items: it goes where the cost (owned games) is lowest
    out = place_games({"Easy": [1], "Hard": [1]}, cap=1, item_cost={"Easy": 30, "Hard": 2})
    assert out == {"Easy": [], "Hard": [1]}
    # but never at the price of placing fewer games: 2 can only go to Hard
    out = place_games({"Easy": [1], "Hard": [1, 2]}, cap=1, item_cost={"Easy": 30, "Hard": 2})
    assert out == {"Easy": [1], "Hard": [2]}
    # with cap 2 both fit in Hard
    out = place_games({"Easy": [1], "Hard": [1, 2]}, cap=2, item_cost={"Easy": 30, "Hard": 2})
    assert out == {"Easy": [], "Hard": [1, 2]}


def test_place_games_tie_break_is_still_maximum_on_random_cases():
    import random
    rng = random.Random(11)
    for _ in range(200):
        n_games, n_items, cap = rng.randint(1, 20), rng.randint(1, 10), rng.randint(1, 3)
        items = {}
        for g in range(1, n_games + 1):
            for i in rng.sample(range(n_items), rng.randint(1, min(4, n_items))):
                items.setdefault(f"I{i}", []).append(g)
        cost = {i: rng.randint(0, 50) for i in items}
        out = place_games(items, cap=cap, item_cost=cost)
        placed = [g for gs in out.values() for g in gs]
        assert len(placed) == len(set(placed)) == _max_flow(items, cap)
        # no single game could move to a cheaper item that still has room
        for i, gs in out.items():
            for g in gs:
                for j in items:
                    if g in items[j] and len(out[j]) < cap:
                        assert cost[j] >= cost[i]


def test_fcm_challenge_prefers_hardest_item_and_lists_other_items():
    from bgg_logic import fcm_games
    scope = pd.DataFrame({"objectid": [1, 2, 3, 4], "name": ["Azul", "Brass", "Cascadia", "Dune"],
                          "own": [True, True, True, True]})
    # Tiles has 3 owned games, Rare 1: Azul (played) goes to Rare
    links = {1: ("Tiles", "Rare"), 2: ("Tiles",), 3: ("Tiles",), 4: ("Other",)}
    p = plays([("2026-01-02", 1), ("2026-01-05", 4)])
    items = fcm_challenge(scope, links, p, "2026-01-01", "2026-12-31").set_index("item")
    assert items.loc["Rare", "placed"] == [1] and items.loc["Tiles", "placed"] == []
    assert items.loc["Tiles", "n_owned"] == 3 and items.loc["Rare", "n_owned"] == 1
    games = fcm_games(items.reset_index(), links, {1: "Azul", 4: "Dune"})
    assert games.to_dict("records") == [
        {"objectid": 1, "name": "Azul", "placed_in": "Rare", "other_items": ["Tiles"]},
        {"objectid": 4, "name": "Dune", "placed_in": "Other", "other_items": []},
    ]
    assert fcm_games(items.iloc[0:0], links).empty
