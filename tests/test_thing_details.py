"""T21: /thing details parser and the game_details frame."""
import os
import sys
import xml.etree.ElementTree as ET

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_api import parse_thing_details  # noqa: E402
from bgg_logic import details_frame  # noqa: E402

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

