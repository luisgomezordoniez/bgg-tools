import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import expansion_base_links, expansions_challenge  # noqa: E402


def make(rows):
    out = []
    for date, gid, n in rows:
        out += [(date, gid, f"G{gid}", False)] * n
    df = pd.DataFrame(out, columns=["date", "objectid", "game_name", "incomplete"])
    df["date"] = pd.to_datetime(df["date"])
    return df


START, END = "2026-01-01", "2026-12-31"

THINGS = [
    {"id": 11, "type": "boardgameexpansion", "name": "Azul: Joker",
     "links": [{"id": 1, "name": "Azul", "inbound": True}, {"id": 99, "name": "Promo", "inbound": False}]},
    {"id": 12, "type": "boardgameexpansion", "name": "Azul: Glazed",
     "links": [{"id": 1, "name": "Azul", "inbound": True}]},
    # one expansion for two base games, plus a link to another expansion
    {"id": 21, "type": "boardgameexpansion", "name": "Brass Promo",
     "links": [{"id": 2, "name": "Brass: Lancashire", "inbound": True},
               {"id": 3, "name": "Brass: Birmingham", "inbound": True},
               {"id": 12, "name": "Azul: Glazed", "inbound": True}]},
    {"id": 31, "type": "boardgameexpansion", "name": "Not owned", "links": [{"id": 4, "name": "Dune", "inbound": True}]},
]
OWNED = pd.DataFrame({"objectid": [11, 12, 21], "name": ["Azul: Joker", "Azul: Glazed", "Brass Promo"]})


def test_links_use_inbound_only_and_can_drop_non_base_targets():
    lk = expansion_base_links(THINGS)
    assert sorted(map(tuple, lk[["expansion_id", "base_id"]].values.tolist())) == [
        (11, 1), (12, 1), (21, 2), (21, 3), (21, 12), (31, 4)]
    lk = expansion_base_links(THINGS, base_ids=[1, 2, 3, 4])
    assert (21, 12) not in set(map(tuple, lk[["expansion_id", "base_id"]].values.tolist()))


def test_groups_owned_expansions_by_base_game():
    lk = expansion_base_links(THINGS, base_ids=[1, 2, 3, 4])
    plays = make([("2026-01-01", 1, 2), ("2026-12-31", 11, 1), ("2025-12-31", 2, 5), ("2027-01-01", 3, 1)])
    out = expansions_challenge(OWNED, lk, plays, START, END).set_index("base_id")
    assert set(out.index) == {1, 2, 3}
    assert 4 not in out.index                       # its expansion isn't owned
    a = out.loc[1]
    assert (a.n_expansions, a.base_plays, a.expansions_played, a.covered) == (2, 2, 1, True)
    assert a.expansions == "Azul: Glazed; Azul: Joker"
    assert not out.loc[2].covered                  # only played the day before the start
    assert not out.loc[3].covered                  # only played after the end
    assert out.loc[2].n_expansions == 1 and out.loc[3].n_expansions == 1  # one expansion, two bases


def test_covered_first_then_by_name():
    lk = expansion_base_links(THINGS, base_ids=[1, 2, 3])
    plays = make([("2026-03-01", 3, 1)])
    out = expansions_challenge(OWNED, lk, plays, START, END)
    assert list(out["base_name"]) == ["Brass: Birmingham", "Azul", "Brass: Lancashire"]


def test_require_expansion_play():
    lk = expansion_base_links(THINGS, base_ids=[1, 2, 3])
    plays = make([("2026-03-01", 1, 3), ("2026-03-01", 21, 1)])
    out = expansions_challenge(OWNED, lk, plays, START, END, require_expansion_play=True).set_index("base_id")
    assert not out.loc[1].covered                  # base played, but no expansion play
    assert out.loc[2].covered and out.loc[3].covered


def test_zero_plays_and_no_expansions():
    lk = expansion_base_links(THINGS, base_ids=[1, 2, 3])
    out = expansions_challenge(OWNED, lk, make([]), START, END)
    assert len(out) == 3 and not out["covered"].any()
    assert expansions_challenge(OWNED.iloc[0:0], lk, make([]), START, END).empty
    assert expansions_challenge(OWNED, lk.iloc[0:0], make([]), START, END).empty


def test_unused_bases_need_their_expansions_own_play():
    """Expansion used unticked: the base play doesn't cover it; an expansion's own play still does."""
    lk = expansion_base_links(THINGS, base_ids=[1, 2, 3])
    plays = make([("2026-03-01", 1, 3), ("2026-03-01", 3, 1), ("2026-04-01", 21, 1)])
    out = expansions_challenge(OWNED, lk, plays, START, END, unused_bases=[1, 3]).set_index("base_id")
    assert not out.loc[1].covered                  # Azul played without its expansions
    assert out.loc[3].covered                      # Brass Promo has its own play
    out = expansions_challenge(OWNED, lk, plays, START, END).set_index("base_id")
    assert out.loc[1].covered
