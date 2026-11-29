"""T20 / T21: /thing details parser, game_details frame, played games outside the collection."""
import os
import sys
import xml.etree.ElementTree as ET

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_api import parse_thing_details  # noqa: E402
from bgg_logic import (  # noqa: E402
    SCOPE_OWNED, SCOPE_PLAYED, STATUS_NOT_IN_COLLECTION,
    details_frame, games_in_scope, played_extra_games, unowned_played_ids,
)

THING_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<items>
  <item type="boardgame" id="290236">
    <thumbnail>https://example.test/sc.jpg</thumbnail>
    <name type="primary" sortindex="1" value="Starship Captains"/>
    <name type="alternate" sortindex="1" value="Raumschiff"/>
    <yearpublished value="2022"/>
    <playingtime value="90"/>
    <link type="boardgamecategory" id="1016" value="Science Fiction"/>
    <link type="boardgamecategory" id="1113" value="Space Exploration"/>
    <link type="boardgamemechanic" id="2041" value="Open Drafting"/>
    <link type="boardgamemechanic" id="2082" value="Worker Placement"/>
    <link type="boardgamefamily" id="5666" value="Players: Games with Solitaire Rules"/>
    <link type="boardgamedesigner" id="12345" value="Peter B. Hoffgaard"/>
    <link type="boardgamepublisher" id="7345" value="Czech Games Edition"/>
    <statistics page="1"><ratings>
      <bayesaverage value="7.06"/>
      <ranks>
        <rank type="subtype" id="1" name="boardgame" friendlyname="Board Game Rank" value="812"/>
        <rank type="family" id="5497" name="strategygames" friendlyname="Strategy" value="500"/>
      </ranks>
      <averageweight value="2.67"/>
    </ratings></statistics>
  </item>
  <item type="boardgameexpansion" id="999">
    <name type="primary" sortindex="1" value="Some Promo"/>
    <yearpublished value="0"/>
    <statistics page="1"><ratings>
      <ranks><rank type="subtype" id="1" name="boardgame" value="Not Ranked"/></ranks>
    </ratings></statistics>
  </item>
</items>"""


def things():
    return parse_thing_details(ET.fromstring(THING_XML))


def test_parse_thing_details_reads_links_rank_and_year():
    sc, promo = things()
    assert sc["objectid"] == 290236 and sc["name"] == "Starship Captains"
    assert sc["type"] == "boardgame" and sc["year"] == 2022 and sc["rank"] == 812
    assert sc["mechanics"] == ["Open Drafting", "Worker Placement"]
    assert sc["categories"] == ["Science Fiction", "Space Exploration"]
    assert sc["families"] == ["Players: Games with Solitaire Rules"]
    assert sc["designers"] == ["Peter B. Hoffgaard"]
    assert sc["avgweight"] == 2.67 and sc["baverage"] == 7.06 and sc["playingtime"] == 90
    # no links, unknown year (0), "Not Ranked", no weight
    assert promo["type"] == "boardgameexpansion"
    assert promo["year"] is None and promo["rank"] is None
    assert promo["mechanics"] == promo["categories"] == promo["designers"] == []
    assert promo["avgweight"] == 0.0


def test_parse_thing_details_none_and_empty():
    assert parse_thing_details(None) == []
    assert parse_thing_details(ET.fromstring(b"<items/>")) == []


def test_details_frame_one_row_per_mechanic():
    df = details_frame(things())
    assert len(df) == 3  # 2 mechanics + 1 empty row for the promo
    sc = df[df["objectid"] == 290236]
    assert list(sc["mechanic"]) == ["Open Drafting", "Worker Placement"]
    assert sc["categories"].iloc[0] == ("Science Fiction", "Space Exploration")
    assert sc["year"].iloc[0] == "2022" and sc["year_int"].iloc[0] == 2022
    promo = df[df["objectid"] == 999].iloc[0]
    assert promo["mechanic"] == "" and promo["year"] == "" and pd.isna(promo["rank"])
    # tuples are hashable, so de-duplicating whole rows works
    assert len(df.drop_duplicates()) == 3


def test_details_frame_empty():
    df = details_frame([])
    assert df.empty and "mechanic" in df and "designers" in df


def plays(*ids, names=None):
    names = names or {}
    return pd.DataFrame({
        "date": pd.to_datetime(["2026-01-01"] * len(ids)),
        "objectid": list(ids),
        "game_name": [names.get(i, f"Game {i}") for i in ids],
    })


COLL = pd.DataFrame({
    "objectid": [1, 2], "name": ["Owned One", "Rated Two"], "year": ["2001", "2002"],
    "rank": [10, None], "own": [True, False], "rating": [None, 8.0],
})


def test_unowned_played_ids():
    p = plays(1, 2, 290236, 290236, 999, 5)
    exp = pd.DataFrame({"objectid": [5]})
    assert unowned_played_ids(p, COLL, exp) == (999, 290236)
    assert unowned_played_ids(p, COLL, None, pd.DataFrame()) == (5, 999, 290236)
    assert unowned_played_ids(None, COLL) == ()
    assert unowned_played_ids(plays(), COLL) == ()
    assert unowned_played_ids(plays(1, 2), COLL) == ()


def test_played_extra_games_fills_from_thing_and_falls_back_to_play_name():
    p = plays(290236, 290236, 999, 777, names={777: "Formaggio"})
    extra = played_extra_games((290236, 777, 999), details_frame(things()), p)
    by_id = extra.set_index("objectid")
    assert by_id.loc[290236, "name"] == "Starship Captains"
    assert by_id.loc[290236, "rank"] == 812 and by_id.loc[290236, "year_int"] == 2022
    assert by_id.loc[290236, "numplays"] == 2
    assert by_id.loc[290236, "designers"] == ("Peter B. Hoffgaard",)
    assert bool(by_id.loc[999, "is_expansion"]) is True
    # BGG didn't return 777: name from the play, no year or rank
    assert by_id.loc[777, "name"] == "Formaggio"
    assert pd.isna(by_id.loc[777, "rank"]) and pd.isna(by_id.loc[777, "year_int"])
    assert by_id.loc[777, "categories"] == ()
    assert set(extra["status"]) == {STATUS_NOT_IN_COLLECTION}
    assert not extra["own"].any()


def test_played_extra_games_empty_cases():
    assert played_extra_games((), None, plays()).empty
    # no details at all (every /thing chunk failed)
    extra = played_extra_games((777,), pd.DataFrame(), plays(777, names={777: "Bad Company"}))
    assert extra.iloc[0]["name"] == "Bad Company" and extra.iloc[0]["numplays"] == 1


def test_games_in_scope_uses_extra_for_played_only():
    p = plays(1, 290236)
    extra = played_extra_games((290236,), details_frame(things()), p)
    played = games_in_scope(COLL, p, SCOPE_PLAYED, extra=extra).set_index("objectid")
    assert set(played.index) == {1, 290236}
    assert played.loc[290236, "rank"] == 812 and played.loc[290236, "year"] == "2022"
    assert played.loc[1, "name"] == "Owned One" and played.loc[1, "rank"] == 10
    # extra rows never leak into other scopes
    assert list(games_in_scope(COLL, p, SCOPE_OWNED, extra=extra)["objectid"]) == [1]
    # without extra, the unowned game is still there, with only its play name
    bare = games_in_scope(COLL, p, SCOPE_PLAYED).set_index("objectid")
    assert bare.loc[290236, "name"] == "Game 290236" and pd.isna(bare.loc[290236, "rank"])
    # an empty extra frame is fine too
    assert len(games_in_scope(COLL, p, SCOPE_PLAYED, extra=extra.iloc[0:0])) == 2
