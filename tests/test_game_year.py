"""Game year = the game's first published year from /thing, not the year of the
version the user picked in the collection (Ra: 1999, not a 2015 edition).

BGG's collection <yearpublished> is the version's year when a version is set;
/thing?versions=1 nests version items that have their own <yearpublished>.
"""
import os
import sys
import xml.etree.ElementTree as ET

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bgg_api  # noqa: E402
from bgg_api import parse_thing_details  # noqa: E402
from bgg_logic import (  # noqa: E402
    SCOPE_PLAYED, apply_thing_years, details_frame, games_in_scope, old_but_good,
    played_extra_games, through_the_years,
)

# /thing for Ra with versions=1: each version item has its own <yearpublished>
THING_WITH_VERSIONS = b"""<?xml version="1.0" encoding="utf-8"?>
<items>
  <item type="boardgame" id="12">
    <name type="primary" sortindex="1" value="Ra"/>
    <versions>
      <item type="boardgameversion" id="200001">
        <name type="primary" sortindex="1" value="English edition 2015"/>
        <yearpublished value="2015"/>
      </item>
      <item type="boardgameversion" id="200002">
        <name type="primary" sortindex="1" value="Renegade edition"/>
        <yearpublished value="2023"/>
      </item>
    </versions>
    <yearpublished value="1999"/>
    <statistics page="1"><ratings><ranks>
      <rank type="subtype" id="1" name="boardgame" value="113"/>
    </ranks></ratings></statistics>
  </item>
</items>"""

# /collection item for Ra with a version picked: the top-level year is the version's
COLLECTION_WITH_VERSION = """<?xml version="1.0" encoding="utf-8"?>
<items totalitems="2">
  <item objecttype="thing" objectid="12" subtype="boardgame" collid="1">
    <name sortindex="1">Ra</name>
    <yearpublished>2015</yearpublished>
    <status own="1" prevowned="0" lastmodified="2023-09-11 00:06:39"/>
    <numplays>8</numplays>
    <version><item type="boardgameversion" id="200001">
      <name type="primary" value="English edition 2015"/><yearpublished value="2015"/>
    </item></version>
  </item>
  <item objecttype="thing" objectid="42" subtype="boardgame" collid="2">
    <name sortindex="1">Tigris &amp; Euphrates</name>
    <yearpublished>1997</yearpublished>
    <status own="1" prevowned="0" lastmodified="2023-09-11 00:06:39"/>
    <numplays>2</numplays>
  </item>
</items>"""

# an owned expansion with a version year: the prefetch leaves expansions out
COLLECTION_EXPANSIONS = """<items totalitems="1">
  <item objecttype="thing" objectid="900" subtype="boardgameexpansion" collid="3">
    <name sortindex="1">Ra: Expansion</name><yearpublished>2016</yearpublished>
    <status own="1" prevowned="0" lastmodified="2023-09-11 00:06:39"/><numplays>0</numplays>
  </item>
  <item objecttype="thing" objectid="901" subtype="boardgameexpansion" collid="4">
    <name sortindex="1">Ra: Played Expansion</name><yearpublished>2020</yearpublished>
    <status own="1" prevowned="0" lastmodified="2023-09-11 00:06:39"/><numplays>1</numplays>
  </item>
</items>"""

THING_YEARS = {12: ("Ra", 1999), 42: ("Tigris & Euphrates", 1997), 50: ("Lost Cities", 1999),
               901: ("Ra: Played Expansion", 2017)}


def test_parse_thing_details_ignores_version_years():
    rows = parse_thing_details(ET.fromstring(THING_WITH_VERSIONS))
    assert len(rows) == 1  # version items aren't games
    assert rows[0]["year"] == 1999


def coll_frame(years):
    return pd.DataFrame({
        "objectid": list(years), "name": ["g"] * len(years),
        "year": [str(y) if y else "" for y in years.values()],
        "year_int": pd.to_numeric(pd.Series([y or None for y in years.values()], dtype=object)),
        "own": True,
    })


def test_apply_thing_years_replaces_version_year():
    coll = coll_frame({12: 2015, 42: 1997, 7: 2001})
    details = details_frame(parse_thing_details(ET.fromstring(THING_WITH_VERSIONS)))
    out = apply_thing_years(coll, details)
    assert out.set_index("objectid")["year_int"].to_dict() == {12: 1999, 42: 1997, 7: 2001}
    assert out.set_index("objectid")["year"].to_dict() == {12: "1999", 42: "1997", 7: "2001"}
    assert coll["year_int"].tolist() == [2015, 1997, 2001]  # input untouched


def test_apply_thing_years_keeps_collection_year_when_thing_has_none():
    coll = coll_frame({12: 2015, 8: None})
    details = details_frame([{"objectid": 12, "name": "Ra", "year": None},
                             {"objectid": 8, "name": "X", "year": None}])
    out = apply_thing_years(coll, details)
    assert out["year_int"].iloc[0] == 2015
    assert pd.isna(out["year_int"].iloc[1]) and out["year"].iloc[1] == ""


@pytest.mark.parametrize("details", [None, pd.DataFrame(), details_frame([])])
def test_apply_thing_years_empty(details):
    coll = coll_frame({12: 2015})
    assert apply_thing_years(coll, details) is coll
    empty = coll.iloc[0:0]
    assert apply_thing_years(empty, details_frame([{"objectid": 12, "year": 1999}])) is empty


def test_ra_counts_for_1999_in_through_the_years_and_old_but_good():
    """With the version year Ra was a 2015 game: missing from 1999 and from Old but Good (<2000)."""
    plays = pd.DataFrame({"date": pd.to_datetime(["2026-01-05", "2026-02-01"]),
                          "objectid": [12, 50], "game_name": ["Ra", "Lost Cities"],
                          "incomplete": False, "is_expansion": False})
    coll = coll_frame({12: 2015})
    details = details_frame([{"objectid": g, "name": n, "year": y} for g, (n, y) in THING_YEARS.items()])
    coll = apply_thing_years(coll, details)
    extra = played_extra_games((50,), details, plays)
    games = games_in_scope(coll, plays, SCOPE_PLAYED, extra=extra)
    tty = through_the_years(games, plays, 1995, 2026, "2026-01-01", "2026-12-31").set_index("year")
    assert sorted(tty.loc[1999, "played"]) == [12, 50]
    assert tty.loc[2015, "played"] == []
    obg = old_but_good(games, plays, 2000, "2026-01-01", "2026-12-31")
    assert sorted(obg["played"]["objectid"]) == [12, 50]


# ── Whole app: Load everything with a fake BGG ──────────────────────────────────
AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
from apptest_timeout import APP_TIMEOUT  # noqa: E402


def fake_get_xml(url, params, token="", **kw):
    if url.endswith("/collection"):
        if params.get("subtype") == "boardgameexpansion":
            return ET.fromstring(COLLECTION_EXPANSIONS)
        return ET.fromstring(COLLECTION_WITH_VERSION)
    if url.endswith("/plays"):
        return ET.fromstring(
            '<plays username="x" total="3" page="1">'
            '<play id="1" date="2026-01-05" quantity="1"><item name="Ra" objectid="12"/></play>'
            '<play id="2" date="2026-02-01" quantity="1"><item name="Lost Cities" objectid="50"/></play>'
            '<play id="3" date="2026-02-02" quantity="1"><item name="Ra: Played Expansion" objectid="901">'
            '<subtypes><subtype value="boardgame"/><subtype value="boardgameexpansion"/></subtypes>'
            '</item></play>'
            '</plays>'
        )
    if url.endswith("/thing"):
        ids = [int(i) for i in str(params["id"]).split(",")]
        return ET.fromstring("<items>" + "".join(
            f'<item type="boardgame" id="{g}"><name type="primary" value="{THING_YEARS[g][0].replace("&", "&amp;")}"/>'
            f'<yearpublished value="{THING_YEARS[g][1]}"/></item>' for g in ids if g in THING_YEARS
        ) + "</items>")
    return None


def test_load_everything_uses_thing_year(monkeypatch):
    monkeypatch.setattr(bgg_api, "get_xml", fake_get_xml)
    monkeypatch.setenv("BGG_TOKEN", "test-token")
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    at.run()
    at.text_input(key="sb_username").set_value("fixture_game_year").run()
    at.session_state["loaded_btn_tty"] = True  # a challenge loaded for the previous user
    [b for b in at.button if "Load everything" in b.label][0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    coll = at.session_state["collection"].set_index("objectid")
    assert coll.loc[12, "year"] == "1999" and coll.loc[12, "year_int"] == 1999
    assert coll.loc[42, "year_int"] == 1997
    assert "loaded_btn_tty" not in at.session_state  # Load everything resets the Load buttons
