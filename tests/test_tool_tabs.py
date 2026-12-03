"""AppTests for the tool tabs outside Challenges: Mechanics Explorer, Compatibility
and Collection, with fixture data (no BGG calls).

Regression test for the live KeyError in Mechanics Explorer: under pandas 3,
``groupby("mechanic").apply(...)`` dropped the ``mechanic`` column it then showed.
"""
import os
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
from apptest_timeout import APP_TIMEOUT  # noqa: E402
from test_app_tabs import GAMES, session  # noqa: E402
import bgg_api  # noqa: E402
import bgg_logic  # noqa: E402

# objectid: (weight, bayes average, playing time); Lost Cities has no weight.
STATS = {12: (2.3, 7.1, 60), 42: (3.0, 7.3, 90), 230802: (1.8, 7.6, 45),
         224517: (3.9, 8.4, 120), 50: (0.0, 6.9, 30)}
# The friend owns Ra, Azul and Lost Cities, with their own ratings and plays.
FRIEND = {12: (7.0, 4), 230802: (9.0, 10), 50: (6.0, 2)}

SORTS = ["Lighter (lower weight)", "Shorter (playing time)", "Highest rated on BGG",
         "Least played by me (heavier games only)"]


def thing_xml(ids):
    items = []
    for gid in ids:
        if gid not in GAMES:
            continue
        name, year, rank, cats, mechs, fams, des, _ = GAMES[gid]
        weight, bayes, minutes = STATS[gid]
        links = "".join(f'<link type="{t}" id="1" value={quoteattr(v)}/>' for t, vals in (
            ("boardgamecategory", cats), ("boardgamemechanic", mechs),
            ("boardgamefamily", fams), ("boardgamedesigner", des)) for v in vals)
        items.append(
            f'<item type="boardgame" id="{gid}"><name type="primary" value={quoteattr(name)}/>'
            f'<yearpublished value="{year}"/><playingtime value="{minutes}"/>{links}'
            f'<statistics><ratings><bayesaverage value="{bayes}"/><averageweight value="{weight}"/>'
            f'<ranks><rank name="boardgame" value="{rank}"/></ranks></ratings></statistics></item>'
        )
    return ET.fromstring(f"<items>{''.join(items)}</items>")


def collection_xml():
    items = "".join(
        f'<item objecttype="thing" objectid="{gid}" subtype="boardgame">'
        f'<name sortindex="1">{GAMES[gid][0].replace("&", "&amp;")}</name>'
        f'<yearpublished>{GAMES[gid][1]}</yearpublished><stats><rating value="{rating}"/></stats>'
        f'<status own="1" prevowned="0" lastmodified="2026-01-01 10:00:00"/>'
        f'<numplays>{plays}</numplays></item>'
        for gid, (rating, plays) in FRIEND.items())
    return ET.fromstring(f'<items totalitems="{len(FRIEND)}">{items}</items>')


def fake_get_xml(url, params, token="", **kw):
    if url.endswith("/thing"):
        return thing_xml([int(i) for i in str(params["id"]).split(",")])
    if url.endswith("/collection") and params.get("username") == "friend":
        return None if params.get("subtype") == "boardgameexpansion" else collection_xml()
    return None


def start(monkeypatch, ratings=(6.5, 8.0, 7.0, 9.0)):
    monkeypatch.setattr(bgg_api, "get_xml", fake_get_xml)
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    state = session()
    coll = state["collection"]
    coll["rating"] = list(ratings)  # varied by default, so the correlations are defined
    coll["numplays"] = [3, 1, 6, 2]
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    assert not at.exception
    return at


@pytest.fixture
def app(monkeypatch):
    return start(monkeypatch)


def ok(at):
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


def widget(items, label):
    found = [w for w in items if w.label == label]
    assert found, f"no widget labelled {label!r}"
    return found[0]


def tables(at):
    return [d.value for d in at.dataframe]


@pytest.mark.parametrize("sort_by", SORTS)
def test_mechanics_explorer_every_sort(app, sort_by):
    at = app
    widget(at.selectbox, "Choose a game to explore").set_value("Azul")
    widget(at.slider, "Max results per mechanic").set_value(5)
    widget(at.selectbox, "Show me games that are…").set_value(sort_by)
    at.run()
    widget(at.button, "Find similar games 🔍").click().run()
    ok(at)
    shown = [t for t in tables(at) if "Mechanic" in t.columns]
    if sort_by.startswith("Least played"):
        return  # every fixture game is light or has one play; only no crash matters here
    assert shown, "no results table"
    # Azul's Tile Placement is shared with Tigris & Euphrates.
    assert "Tigris & Euphrates" in set(shown[0]["Game"])
    at.run()
    ok(at)


def test_mechanics_explorer_rerun_with_cached_details(app):
    at = app
    for game in ["Ra", "Brass: Birmingham"]:
        widget(at.selectbox, "Choose a game to explore").set_value(game).run()
        widget(at.button, "Find similar games 🔍").click().run()
        ok(at)
    at.run()
    ok(at)


def test_compatibility_with_a_friend(app):
    at = app
    widget(at.text_input, "Friend's BGG username").set_value("friend")
    widget(at.button, "Calculate compatibility").click().run()
    ok(at)
    text = " ".join(m.value for m in at.markdown)
    assert "Games in common" in text or "GAMES IN COMMON" in text.upper()
    at.run()
    ok(at)


def compatibility_cards(at):
    widget(at.text_input, "Friend's BGG username").set_value("friend")
    widget(at.button, "Calculate compatibility").click().run()
    ok(at)
    return " ".join(m.value for m in at.markdown if "score-strip" in m.value)


def test_compatibility_varied_ratings_get_a_taste_label(app):
    cards = compatibility_cards(app)
    assert any(lbl in cards for lbl in ("taste", "overlap")), cards
    assert bgg_logic.NO_VARIETY not in cards


def test_compatibility_constant_ratings_get_no_taste_label(monkeypatch):
    """Every game of mine rated 8: r is undefined, so no taste label (it used to say
    "🌟 Very similar taste", since NaN fails every threshold)."""
    cards = compatibility_cards(start(monkeypatch, ratings=(8.0,) * 4))
    assert bgg_logic.NO_VARIETY in cards
    assert "taste" not in cards.replace(bgg_logic.NO_VARIETY, "")
    assert "N/A" in cards  # the Rating correlation card


def test_safe_corr_and_taste_label():
    s = pd.Series
    assert bgg_logic.safe_corr(s([8, 8, 8]), s([6, 7, 9])) is None      # one side constant
    assert bgg_logic.safe_corr(s([6, 7, 9]), s([8, 8, 8])) is None
    assert bgg_logic.safe_corr(s([7.0, None]), s([6.0, 8.0])) is None   # one shared rated game
    assert bgg_logic.safe_corr(s([], dtype=float), s([], dtype=float)) is None
    assert bgg_logic.safe_corr(s([1, 2, 3]), s([2, 4, 7])) == pytest.approx(0.9934, abs=1e-4)
    for r in (None, float("nan")):
        assert bgg_logic.taste_label(r) == (bgg_logic.NO_VARIETY, "subtext")
    assert bgg_logic.taste_label(-0.2)[0] == "🔴 Very different taste"
    assert bgg_logic.taste_label(0.2)[0] == "🟡 Some common taste"
    assert bgg_logic.taste_label(0.5)[0] == "🌟 Very similar taste"


def test_compatibility_needs_a_username(app):
    at = app
    widget(at.button, "Calculate compatibility").click().run()
    assert not at.exception
    assert any("username" in w.value for w in at.warning)


COLLECTION_SORTS = ["Name (A–Z)", "Rating ↓", "Plays ↓", "Year ↓", "Recently modified"]


def collection_table(at):
    return next(t for t in tables(at) if "Your Rating" in t.columns)


def test_collection_tab_sorts_and_filters(app):
    at = app
    assert len(collection_table(at)) == 4
    for sort_opt in COLLECTION_SORTS:
        widget(at.selectbox, "Sort by").set_value(sort_opt).run()
        ok(at)
    widget(at.selectbox, "Sort by").set_value("Rating ↓").run()
    assert collection_table(at)["Game"].iloc[0] == "Brass: Birmingham"
    widget(at.number_input, "Min plays").set_value(3).run()
    assert set(collection_table(at)["Game"]) == {"Ra", "Azul"}
    widget(at.checkbox, "Rated only").check().run()
    ok(at)
    at.run()
    ok(at)


def test_top_per_group_matches_old_apply():
    df = pd.DataFrame({"m": ["a", "a", "a", "b", "b", "c"], "x": [3.0, 1.0, None, 2.0, 2.0, None],
                       "name": list("pqrstu")})
    got = bgg_logic.top_per_group(df, "m", "x", 2)
    assert list(got.columns) == ["m", "x", "name"]
    assert list(got["name"]) == ["q", "p", "s", "t"]
    top = bgg_logic.top_per_group(df, "m", "x", 1, largest=True)
    assert list(top["name"]) == ["p", "s"]
