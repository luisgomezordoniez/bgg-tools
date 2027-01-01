"""Run the whole Streamlit script with fixture data (no BGG calls) and click the
challenges that read /thing details, twice, so the second run hits the cache.

Regression test for the live crash "CacheReplayClosureError" (a cached function
drew a progress bar; replaying it on a cache hit failed).
"""
import datetime as dt
import os
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
from apptest_timeout import APP_TIMEOUT  # noqa: E402
from challenge_nav import open_challenge, show  # noqa: E402,F401
import bgg_api  # noqa: E402

# objectid: (name, year, rank, categories, mechanics, families, designers, owned)
GAMES = {
    12: ("Ra", 1999, 250, ["Ancient"], ["Auction / Bidding"], ["Theme: Egypt"], ["Reiner Knizia"], True),
    42: ("Tigris & Euphrates", 1997, 120, ["Ancient"], ["Tile Placement"], ["Theme: Mesopotamia"], ["Reiner Knizia"], True),
    230802: ("Azul", 2017, 80, ["Abstract Strategy"], ["Tile Placement", "Set Collection"], ["Components: Tiles"], ["Michael Kiesling"], True),
    224517: ("Brass: Birmingham", 2018, 1, ["Economic"], ["Hand Management"], ["Country: England"], ["Martin Wallace"], True),
    50: ("Lost Cities", 1999, 600, ["Card Game"], ["Hand Management"], [], ["Reiner Knizia"], False),  # played, not owned
}
# The challenges default to the current year, so the plays are in it (and one the year before):
# the tests keep passing when a new year starts.
YEAR = dt.date.today().year


def fixture_plays(year=YEAR):
    return [(f"{year}-01-05", 12), (f"{year}-02-01", 230802), (f"{year}-02-03", 230802), (f"{year}-03-01", 50),
            (f"{year - 1}-06-01", 42), (f"{year}-04-01", 224517)]


def thing_xml(ids):
    items = []
    for gid in ids:
        if gid not in GAMES:
            continue
        name, year, rank, cats, mechs, fams, des, _ = GAMES[gid]
        links = "".join(f'<link type="{t}" id="1" value={quoteattr(v)}/>' for t, vals in (
            ("boardgamecategory", cats), ("boardgamemechanic", mechs),
            ("boardgamefamily", fams), ("boardgamedesigner", des)) for v in vals)
        items.append(
            f'<item type="boardgame" id="{gid}"><name type="primary" value={quoteattr(name)}/>'
            f'<yearpublished value="{year}"/>{links}<statistics><ratings><ranks>'
            f'<rank name="boardgame" value="{rank}"/></ranks></ratings></statistics></item>'
        )
    return ET.fromstring(f"<items>{''.join(items)}</items>")


def fake_get_xml(url, params, token="", **kw):
    if url.endswith("/thing"):
        return thing_xml([int(i) for i in str(params["id"]).split(",")])
    return None


def session(year=YEAR):
    owned = [g for g, v in GAMES.items() if v[7]]
    coll = pd.DataFrame({
        "objectid": owned, "name": [GAMES[g][0] for g in owned],
        "year": [str(GAMES[g][1]) for g in owned], "rating": [8.0] * len(owned), "numplays": 1,
        "status": "Owned", "thumbnail": "", "last_modified": "", "own": True,
        "rank": [GAMES[g][2] for g in owned], "is_expansion": False,
    })
    coll["last_modified_dt"] = pd.NaT
    coll["year_int"] = pd.to_numeric(coll["year"])
    plays = pd.DataFrame(fixture_plays(year), columns=["date", "objectid"])
    plays["date"] = pd.to_datetime(plays["date"])
    plays["game_name"] = plays["objectid"].map(lambda g: GAMES[g][0])
    plays["incomplete"] = False
    plays["is_expansion"] = False
    return {"collection": coll, "expansions": pd.DataFrame(), "all_plays": plays,
            "played_extra_ids": (50,), "username": "fixture"}


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(bgg_api, "get_xml", fake_get_xml)
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    for k, v in session().items():
        at.session_state[k] = v
    at.run()
    assert not at.exception
    return at


def click(at, key):
    show(at, key)
    at.button(key=key).click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


SCOPES = ["Owned only", "All played games"]


@pytest.mark.parametrize("btn,prefix", [("btn_fcm", "fcm"), ("btn_tty", "tty"), ("btn_obg", "obg"),
                                        ("btn_fdz", "fdz")])
def test_details_tabs_survive_cache_hits(app, btn, prefix):
    at = app
    for scope in SCOPES:
        show(at, f"{prefix}_set_scope")
        at.selectbox(key=f"{prefix}_set_scope").set_value(scope).run()
        click(at, btn)
        at.run()  # plain rerun (everything cached now)
        assert not at.exception, [e.value for e in at.exception]
        click(at, btn)  # cache hit for every /thing batch


def test_fcm_kinds(app):
    at = app
    for kind in ["Family", "Category", "Mechanic"]:
        show(at, "fcm_kind")
        at.radio(key="fcm_kind").set_value(kind).run()
        click(at, "btn_fcm")
    assert any("Games placed" in m.value for m in at.markdown)


def test_rerun_after_all_tabs_loaded(app):
    at = app
    for btn in ["btn_fcm", "btn_tty", "btn_obg", "btn_fdz", "btn_centuries"]:
        click(at, btn)
    at.run()
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def test_error_in_one_tab_stays_in_that_tab(monkeypatch, app):
    """tab_guard: a crash in Old but Good shows st.error in its place, not a raw traceback."""
    import bgg_logic

    def boom(*a, **k):
        raise KeyError("boom")
    monkeypatch.setattr(bgg_logic, "old_but_good", boom)
    at = app
    show(at, "btn_obg")
    at.button(key="btn_obg").click().run()
    assert any("Old but Good hit an error" in e.value for e in at.error)
    # the only exception element is the one shown in the tab's Details expander
    assert [e.message for e in at.exception] == ["'boom'"]
    # the page around it still works: the challenge picker is drawn
    assert at.radio(key="ch_pick").value == "obg"
    monkeypatch.undo()
    monkeypatch.setattr(bgg_api, "get_xml", fake_get_xml)
    click(at, "btn_tty")  # another challenge works on the next run


# ── Load buttons only gate the first run (settings recompute afterwards) ──────
CHALLENGE_BUTTONS = ["btn_calendar", "btn_centuries", "btn_purge", "btn_fd", "btn_peryear", "btn_nxn",
                     "btn_sc", "btn_hi", "btn_dv", "btn_mn", "btn_dd", "btn_ex", "btn_fcm", "btn_tty",
                     "btn_obg", "btn_fdz"]


def page_elements(at):
    main = at.main  # the sidebar's "details loaded" caption may change on the first rerun
    return ([m.value for m in main.markdown] + [len(d.value) for d in main.dataframe] + [c.value for c in main.caption]
            + [i.value for i in main.info] + [x.value for x in main.success])


@pytest.mark.parametrize("btn", CHALLENGE_BUTTONS)
def test_challenge_stays_after_a_rerun(app, btn):
    at = app
    before = page_elements(at)
    click(at, btn)
    loaded = page_elements(at)
    assert loaded != before, f"{btn} showed nothing"
    at.run()  # e.g. a widget changed somewhere else on the page
    assert not at.exception, [e.value for e in at.exception]
    assert page_elements(at) == loaded


def test_play_calendar_target_changes_after_load(app):
    at = app
    click(at, "btn_calendar")
    assert any("with 3+ plays" in m.value for m in at.markdown)
    at.number_input(key="calp_target").set_value(1).run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("with 1+ plays" in m.value for m in at.markdown)
    assert not any("with 3+ plays" in m.value for m in at.markdown)


def test_favorite_designer_scope_changes_after_load(app):
    at = app
    show(at, "fdz_set_scope")
    at.selectbox(key="fdz_set_scope").set_value("Owned only").run()
    click(at, "btn_fdz")
    owned = at.multiselect(key="fdz_pick").options
    at.selectbox(key="fdz_set_scope").set_value("All played games").run()
    assert not at.exception, [e.value for e in at.exception]
    played = at.multiselect(key="fdz_pick").options
    assert owned != played  # Lost Cities (played, not owned) adds a Knizia game
    assert any("Reiner Knizia (2 played" in o for o in played), played



def test_no_date_without_play_tab(app):
    """Play Calendar is called No Date Without Play; the export keeps its file name."""
    at = app
    show(at, "btn_calendar")
    labels = at.radio(key="ch_pick").options
    assert any(o.startswith("📅 No Date Without Play") for o in labels)
    assert not any("Play Calendar" in o for o in labels)
    click(at, "btn_calendar")
    assert any(m.value == "#### No Date Without Play" for m in at.markdown)
    assert at.get("download_button")  # the BGG post is there
    # AppTest doesn't expose download file names: check the source keeps the old one
    src = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
    assert 'f"play_calendar_{calp_start.year}.txt", "calp_post"' in src


def _cen_bands(at):
    tbl = [d.value for d in at.main.dataframe if "Rank band" in d.value.columns][0]
    return {r["Rank band"]: r["Games played"] for _, r in tbl.iterrows() if r["Games played"] != "—"}


def test_centuries_jan1_snapshot_and_live(app):
    """T27: Ranks = Jan 1 snapshot reads data/ranks/2026-01-01.csv (Ra 118 there);
    Live uses the fixture's rank (Ra 250); a year without a file falls back to live."""
    at = app
    at.session_state["all_plays"] = session(2026)["all_plays"]  # the year of that file
    show(at, "cen_set_start")
    at.date_input(key="cen_set_start").set_value(dt.date(2026, 1, 1)).run()
    at.date_input(key="cen_set_end").set_value(dt.date(2026, 12, 31)).run()
    assert at.radio(key="cen_set_ranking").value == "Jan 1 snapshot"
    click(at, "btn_centuries")
    jan1 = _cen_bands(at)
    assert any("Ra" in v for k, v in jan1.items() if k.startswith("101"))
    assert any("Ranks as of 2026/01/01" in c.value for c in at.main.caption)
    at.radio(key="cen_set_ranking").set_value("Live").run()
    live = _cen_bands(at)
    assert any("Ra" in v for k, v in live.items() if k.startswith("201"))
    at.radio(key="cen_set_ranking").set_value("Jan 1 snapshot").run()
    at.date_input(key="cen_set_start").set_value(dt.date(YEAR + 3, 1, 1)).run()
    assert not at.exception
    assert any(f"No ranking snapshot for {YEAR + 3}/01/01" in i.value for i in at.main.info)


def test_play_purge_challenge_year(app):
    """Cutoff = Dec 31 of (challenge year − N − 1); the year defaults to next year in December."""
    from bgg_logic import default_challenge_year
    at = app
    show(at, "purge_year")
    assert at.number_input(key="purge_year").value == default_challenge_year(dt.date.today())
    at.number_input(key="purge_year").set_value(YEAR + 1).run()
    click(at, "btn_purge")
    assert any(f"Cutoff: {YEAR - 1}/12/31" in c.value for c in at.main.caption)
    games = [d.value for d in at.main.dataframe if "Last played" in d.value.columns][0]
    assert games["Game"].tolist() == ["Tigris & Euphrates"]  # last play in June of last year
    at.number_input(key="purge_n").set_value(2).run()
    assert any(f"Cutoff: {YEAR - 2}/12/31" in c.value for c in at.main.caption)
    games = [d.value for d in at.main.dataframe if "Last played" in d.value.columns][0]
    assert games.empty


def _py_table(at):
    return [d.value for d in at.main.dataframe if "Streak" in d.value.columns][0]


def test_played_each_year_streak_filters(app):
    at = app
    show(at, "py_year")
    at.date_input(key="py_set_end").set_value(dt.date(YEAR, 12, 31)).run()  # default: today, before most fixture plays early in the year
    at.number_input(key="py_year").set_value(YEAR).run()
    click(at, "btn_peryear")
    tbl = _py_table(at)
    assert tbl.iloc[0]["Game"] == "Tigris & Euphrates" and tbl.iloc[0]["Streak"] == 1  # sorted by streak
    assert dict(zip(tbl["Game"], tbl[f"Played in {YEAR}"]))["Azul"] == "Yes"
    at.number_input(key="py_min_streak").set_value(1).run()
    assert _py_table(at)["Game"].tolist() == ["Tigris & Euphrates"]
    at.checkbox(key="py_not_yet").check().run()
    assert _py_table(at)["Game"].tolist() == ["Tigris & Euphrates"]  # not played this year
    at.number_input(key="py_year").set_value(YEAR + 1).run()  # streaks up to this year
    assert sorted(_py_table(at)["Game"]) == ["Azul", "Brass: Birmingham", "Ra"]


def test_fcm_played_games_table(app):
    at = app
    show(at, "fcm_kind")
    at.radio(key="fcm_kind").set_value("Mechanic").run()
    at.selectbox(key="fcm_set_scope").set_value("All played games").run()
    click(at, "btn_fcm")
    tbl = [d.value for d in at.main.dataframe if "Placed in" in d.value.columns][0]
    rows = dict(zip(tbl["Game"], zip(tbl["Placed in"], tbl["Other possible mechanics"])))
    # Azul has Tile Placement (2 owned games) and Set Collection (1): it goes to Set Collection
    assert rows["Azul"] == ("Set Collection", "Tile Placement")
    assert set(rows) == {"Ra", "Azul", "Lost Cities", "Brass: Birmingham"}
    items = pd.concat([d.value for d in at.main.dataframe if "Owned games" in d.value.columns])
    assert dict(zip(items["Mechanic"], items["Owned games"]))["Tile Placement"] == 2


EXP_ID = 9001  # an owned expansion of Ra


def fake_with_expansion(url, params, token="", **kw):
    if url.endswith("/thing"):
        ids = [int(i) for i in str(params["id"]).split(",")]
        root = thing_xml([i for i in ids if i != EXP_ID])
        if EXP_ID in ids:
            root.append(ET.fromstring(
                f'<item type="boardgameexpansion" id="{EXP_ID}"><name type="primary" value="Ra: Exp"/>'
                '<link type="boardgameexpansion" id="12" value="Ra" inbound="true"/></item>'))
        return root
    return None


def test_expansions_expansion_used_checkbox(monkeypatch):
    monkeypatch.setattr(bgg_api, "get_xml", fake_with_expansion)
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    s = session()
    s["expansions"] = pd.DataFrame({"objectid": [EXP_ID], "name": ["Ra: Exp"], "year": ["2001"],
                                    "own": [True], "status": ["Owned"], "is_expansion": [True],
                                    "rating": [None], "numplays": [0]})
    for k, v in s.items():
        at.session_state[k] = v
    at.run()
    show(at, "ex_set_start")
    at.date_input(key="ex_set_start").set_value(dt.date(YEAR, 1, 1)).run()
    at.date_input(key="ex_set_end").set_value(dt.date(YEAR, 12, 31)).run()
    click(at, "btn_ex")
    level = [m.value for m in at.main.markdown if m.value.startswith("**Level")]
    assert level and "1 / 50" in level[0]
    assert any(m.value == "##### Base games played in the period (1)" for m in at.main.markdown)
    # untick Ra's box (row 0) the way the editor reports it
    key = [k for k in at.session_state if str(k).startswith("ex_used_")][0]
    at.session_state[key] = {"edited_rows": {0: {"Expansion used": False}}, "added_rows": [], "deleted_rows": []}
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    level = [m.value for m in at.main.markdown if m.value.startswith("**Level")]
    assert "0 / 50" in level[0]
    assert at.session_state["ex_unused_bases"] == {12}


def test_magic_number_new_games_in_the_period(app):
    at = app
    show(at, "mn_set_start")
    at.date_input(key="mn_set_start").set_value(dt.date(YEAR, 1, 1)).run()
    click(at, "btn_mn")
    html = " ".join(m.value for m in at.main.markdown)
    assert "New games in the period" in html and "At the start</div>" not in html
    # Ra, Azul, Brass: first plays this year (T&E was played last year)
    assert any(m.value == "##### New games in the period (3)" for m in at.main.markdown)
    assert any("Magic Number at the start: 3" in c.value for c in at.main.caption)


# ── Every sub-tab: a setting changed after Load changes the output ────────────
def main_output(at):
    m = at.main
    return ([x.value for x in m.markdown] + [d.value.to_csv() for d in m.dataframe] + [c.value for c in m.caption]
            + [i.value for i in m.info] + [s.value for s in m.success] + [c.value for c in m.code]
            + [w.value for w in m.warning])


# button, widget kind, key, new value (one per Challenges sub-tab)
SETTING_CHANGES = [
    ("btn_calendar", "number_input", "calp_target", 1),
    ("btn_centuries", "radio", "cen_kind", "Decades"),
    ("btn_purge", "number_input", "purge_n", 2),
    ("btn_fd", "selectbox", "fd_level", "Easy"),
    ("btn_peryear", "number_input", "py_min_streak", 1),
    ("btn_nxn", "number_input", "nxn_n", 3),
    ("btn_sc", "number_input", "sc_n", 3),
    ("btn_hi", "number_input", "hi_target", 3),
    ("btn_dv", "date_input", "dv_set_start", dt.date(YEAR - 1, 1, 1)),
    ("btn_mn", "date_input", "mn_set_start", dt.date(YEAR - 1, 1, 1)),
    ("btn_dd", "selectbox", "dd_level", "Easy"),
    ("btn_ex", "date_input", "ex_set_start", dt.date(2020, 1, 1)),
    ("btn_fcm", "number_input", "fcm_per", 2),
    ("btn_tty", "date_input", "tty_set_end", dt.date(YEAR + 1, 12, 31)),
    ("btn_obg", "number_input", "obg_cut", 2018),
    ("btn_fdz", "selectbox", "fdz_level", "Easy"),
]


def test_setting_changes_cover_every_sub_tab():
    assert [b for b, *_ in SETTING_CHANGES] == CHALLENGE_BUTTONS


@pytest.mark.parametrize("btn,kind,key,value", SETTING_CHANGES, ids=[c[0] for c in SETTING_CHANGES])
def test_setting_change_after_load_changes_output(monkeypatch, btn, kind, key, value):
    monkeypatch.setattr(bgg_api, "get_xml", fake_with_expansion)
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    s = session()
    s["expansions"] = pd.DataFrame({"objectid": [EXP_ID], "name": ["Ra: Exp"], "year": ["2001"],
                                    "own": [True], "status": ["Owned"], "is_expansion": [True],
                                    "rating": [None], "numplays": [0]})
    for k, v in s.items():
        at.session_state[k] = v
    at.run()
    if btn == "btn_ex":  # Ra (the expansion's base game) is played this year
        show(at, "ex_set_start")
        at.date_input(key="ex_set_start").set_value(dt.date(YEAR, 1, 1)).run()
    click(at, btn)
    before = main_output(at)
    widget = getattr(at, kind)(key=key)
    assert widget.value != value
    widget.set_value(value).run()
    assert not at.exception, [e.value for e in at.exception]
    assert main_output(at) != before, f"{key} = {value!r} didn't change {btn}'s output"


def test_favorite_designer_picks_follow_the_level(app):
    """Picks follow the level's designer count until the user picks by hand."""
    at = app
    click(at, "btn_fdz")
    assert len(at.multiselect(key="fdz_pick").value) == 3  # Normal
    at.selectbox(key="fdz_level").set_value("Easy").run()
    assert len(at.multiselect(key="fdz_pick").value) == 1
    at.multiselect(key="fdz_pick").set_value(["Martin Wallace", "Reiner Knizia"]).run()
    at.selectbox(key="fdz_level").set_value("Hard").run()  # a hand pick stays
    assert at.multiselect(key="fdz_pick").value == ["Martin Wallace", "Reiner Knizia"]


def test_through_the_years_last_year_follows_end_date(app):
    at = app
    click(at, "btn_tty")
    at.date_input(key="tty_set_end").set_value(dt.date(YEAR + 1, 12, 31)).run()
    assert at.number_input(key="tty_last").value == YEAR + 1
    at.number_input(key="tty_last").set_value(2020).run()
    at.date_input(key="tty_set_end").set_value(dt.date(YEAR + 2, 12, 31)).run()
    assert at.number_input(key="tty_last").value == 2020  # typed by hand: kept


def _expander_of(at, key):
    """Label of the expander that holds the widget with ``key``."""
    for exp in at.main.expander:
        if any(getattr(w, "key", None) == key for w in exp.number_input):
            return exp.label
    return None


def test_no_date_without_play_plays_per_date_in_settings(app):
    at = app
    show(at, "calp_target")
    assert _expander_of(at, "calp_target") == "Settings"
    click(at, "btn_calendar")
    post = [c.value for c in at.main.code][0]
    assert "I'll try" not in post and "plays per date" not in post
    assert post.startswith("Progress:")  # no intro line by default


def _purge_screen_and_post(at):
    tbl = [d.value for d in at.main.dataframe if "Last played" in d.value.columns][0]
    post = [c.value for c in at.main.code if "Progress:" in c.value][0]
    rows = [l.split("\t")[1] for l in post.splitlines() if l.startswith((":star:", ":nostar:"))]
    return tbl, rows, post


def test_play_purge_post_is_the_list_on_screen(app):
    """The post lists exactly the on-screen games; Min lifetime plays = 1 leaves the
    never-played games out of both, even with Include unplayed on."""
    at = app
    show(at, "purge_year")
    at.number_input(key="purge_year").set_value(YEAR).run()
    click(at, "btn_purge")
    tbl, rows, post = _purge_screen_and_post(at)
    assert rows == tbl["Game"].tolist() and rows
    at.radio(key="purge_mode").set_value("Custom date").run()
    at.date_input(key=f"purge_cutoff_date_{YEAR}").set_value(dt.date(YEAR - 1, 12, 31)).run()
    at.checkbox(key="purge_set_include_unplayed").check().run()
    # Ra, Azul and Brass have no play before this year: "Never" on screen, "Never played" in the post
    tbl, rows, post = _purge_screen_and_post(at)
    assert rows == tbl["Game"].tolist()
    assert "[b]Never played[/b]" in post and "Never" in set(tbl["Last played"])
    at.number_input(key="purge_set_min_plays").set_value(1).run()
    tbl, rows, post = _purge_screen_and_post(at)
    assert rows == tbl["Game"].tolist() == ["Tigris & Euphrates"]
    assert "Never played" not in post and "Never" not in set(tbl["Last played"])


# button, intro key: every challenge with a BGG post
POST_INTROS = [("btn_calendar", "calp"), ("btn_centuries", "cen"), ("btn_purge", "pp"), ("btn_fd", "fd"),
               ("btn_ex", "ex"), ("btn_tty", "tty"), ("btn_fdz", "fdz")]


@pytest.mark.parametrize("btn,key", POST_INTROS, ids=[p[1] for p in POST_INTROS])
def test_post_intro_is_empty_by_default(monkeypatch, btn, key):
    """Every BGG post has an Intro box, empty by default: no intro line in the post
    then; typed text goes at its place in the post."""
    monkeypatch.setattr(bgg_api, "get_xml", fake_with_expansion)
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    s = session()
    s["expansions"] = pd.DataFrame({"objectid": [EXP_ID], "name": ["Ra: Exp"], "year": ["2001"],
                                    "own": [True], "status": ["Owned"], "is_expansion": [True],
                                    "rating": [None], "numplays": [0]})
    for k, v in s.items():
        at.session_state[k] = v
    at.run()
    click(at, btn)
    box = at.text_area(key=f"{key}_post_intro")
    assert box.label == "Intro" and box.value == ""
    # the post's own settings sit in the BGG post box, above the post
    assert any(any(t.key == f"{key}_post_intro" for t in e.text_area) and e.code
               for e in at.main.expander if e.label == "BGG post")
    post = [c.value for c in at.main.code][0]
    for placeholder in ("I'll use the rankings", "I will try to get", "I will aim", "I own [b]", "I'll try"):
        assert placeholder not in post
    show(at, f"{key}_post_intro")
    at.text_area(key=f"{key}_post_intro").set_value("ZZ my intro").run()
    assert "ZZ my intro" in [c.value for c in at.main.code][0]


def _fdz_post(at):
    posts = [c.value for c in at.main.code if "[b]Reiner Knizia[/b]" in c.value or "[b]Martin Wallace[/b]" in c.value]
    return posts[0] if posts else None


def test_favorite_designer_post_shows(app):
    """T48: the BGG post is there after Load, in both goal modes and after a scope
    change; with no designer picked a message says why it's missing."""
    at = app
    click(at, "btn_fdz")
    assert any(e.label == "BGG post" for e in at.main.expander)
    post = _fdz_post(at)
    assert post and post.startswith("[b]Progress:")
    at.radio(key="fdz_mode").set_value("All owned games").run()
    assert _fdz_post(at)
    at.selectbox(key="fdz_set_scope").set_value("Owned only").run()
    assert _fdz_post(at)
    at.multiselect(key="fdz_pick").set_value([]).run()
    assert _fdz_post(at) is None
    assert any("Pick at least one designer" in i.value for i in at.main.info)


UNPLAYED_CAPTION = "Unplayed games are excluded because Min lifetime plays is 1 or more."


@pytest.mark.parametrize("prefix", ["purge", "fd", "hi", "ex"])
def test_include_unplayed_disabled_when_min_plays_is_one(app, prefix):
    """Every tab with the play-count filter: Min lifetime plays >= 1 disables the
    Include unplayed toggle and says why; back to 0 enables it again."""
    at = app
    show(at, f"{prefix}_set_include_unplayed")
    box = at.checkbox(key=f"{prefix}_set_include_unplayed")
    assert not box.disabled
    assert UNPLAYED_CAPTION not in [c.value for c in at.main.caption]
    show(at, f"{prefix}_set_min_plays")
    at.number_input(key=f"{prefix}_set_min_plays").set_value(1).run()
    assert not at.exception, [e.value for e in at.exception]
    show(at, f"{prefix}_set_include_unplayed")
    assert at.checkbox(key=f"{prefix}_set_include_unplayed").disabled
    assert UNPLAYED_CAPTION in [c.value for c in at.main.caption]
    show(at, f"{prefix}_set_min_plays")
    at.number_input(key=f"{prefix}_set_min_plays").set_value(0).run()
    show(at, f"{prefix}_set_include_unplayed")
    assert not at.checkbox(key=f"{prefix}_set_include_unplayed").disabled


def test_play_count_filter_tabs_are_all_tested():
    src = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
    import re
    with_filter = set(re.findall(r'challenge_settings\(\s*"(\w+)",\s*show=\[[^\]]*"play_count"', src))
    assert with_filter == {"purge", "fd", "hi", "ex"}


def _post_with(at, text):
    return [c.value for c in at.main.code if text in c.value]


def test_nxn_post_settings(app):
    at = app
    show(at, "nxn_n")
    at.number_input(key="nxn_n").set_value(3).run()
    click(at, "btn_nxn")
    post = _post_with(at, "[b]Progress:")[0]
    assert "\tAzul" in post and "[thing=" not in post
    at.checkbox(key="nxn_post_links").check().run()
    at.text_area(key="nxn_post_intro").set_value("My 3x3").run()
    post = _post_with(at, "[b]Progress:")[0]
    assert post.startswith("My 3x3\n") and "[thing=230802][/thing]" in post


def test_staircase_posts_and_lifetime_toggle(app):
    at = app
    show(at, "sc_n")
    at.number_input(key="sc_n").set_value(2).run()
    click(at, "btn_sc")
    assert _post_with(at, "\tstep 2\t")
    at.toggle(key="sc_set_historical").set_value(True).run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.number_input(key="sc_top").value == 2  # Azul: 2 lifetime plays
    post = _post_with(at, "steps[/b]")[0]
    assert post.startswith("[b]Progress: 2/2 steps[/b]") and "step 2 (2 plays)\tAzul" in post
    at.number_input(key="sc_top").set_value(4).run()
    post = _post_with(at, "steps[/b]")[0]
    assert post.startswith("[b]Progress: 1/4 steps[/b]") and "step 4 (2 plays, 2 to go)\t[i]Azul[/i]" in post


def test_h_index_post(app):
    at = app
    show(at, "hi_target")
    at.number_input(key="hi_target").set_value(2).run()
    click(at, "btn_hi")
    post = _post_with(at, "[b]Progress:")[0]
    assert post.startswith("[b]Progress: 1/2[/b]") and post.endswith(":star:\tAzul")
    assert "\t1 to go\n" in post
    at.text_input(key="hi_post_missing").set_value("39147").run()
    post = _post_with(at, "[b]Progress:")[0]
    assert "\t[microbadge=39147] 1\n" in post and "to go" not in post
    assert post.index(":nostar:") < post.index(":star:\tAzul")


def test_diversity_post(app):
    at = app
    click(at, "btn_dv")
    post = _post_with(at, "Slots left")[0]
    assert post.startswith("[b]Progress: 4/100[/b]") and ":star:\tNTM\tRa" in post


def test_magic_number_post(app):
    at = app
    show(at, "mn_set_start")
    at.date_input(key="mn_set_start").set_value(dt.date(YEAR, 1, 1)).run()
    click(at, "btn_mn")
    post = _post_with(at, "Magic Number:")[0]
    assert post.startswith("[b]Progress: 3/3[/b]") and ":star:\tJan 05\tRa" in post


def test_old_but_good_post(app):
    at = app
    click(at, "btn_obg")
    post = _post_with(at, "[b]Progress:")[0]
    assert post.startswith("[b]Progress: 2/18[/b]") and ":star:\t1999\tRa" in post


def test_fcm_post(app):
    at = app
    show(at, "fcm_kind")
    at.radio(key="fcm_kind").set_value("Mechanic").run()
    click(at, "btn_fcm")
    post = _post_with(at, "[b]Progress:")[0]
    assert post.startswith("[b]Progress: 3/25[/b]") and "[b]Set Collection[/b]\n:star:\tAzul" in post


def test_played_each_year_post(app):
    at = app
    show(at, "py_year")
    at.number_input(key="py_year").set_value(YEAR).run()
    click(at, "btn_peryear")
    at.number_input(key="py_post_n").set_value(1).run()
    post = _post_with(at, f"years ({YEAR - 1}–{YEAR - 1})")[0]
    assert post.startswith("[b]Progress: 0/1[/b]") and ":nostar:\tTigris & Euphrates" in post
    at.number_input(key="py_post_m").set_value(3).run()
    assert _post_with(at, f"years ({YEAR - 1}–{YEAR - 1})")[0].startswith("[b]Progress: 0/3[/b]")


# ── Challenge picker: a card per challenge, only the picked one runs ──────────
from challenge_list import CHALLENGES, CHALLENGE_KINDS, LOAD_BUTTONS, PICKER_KEYS  # noqa: E402


def test_every_challenge_is_listed_once():
    listed = [c for ids in CHALLENGE_KINDS.values() for c in ids]
    assert sorted(listed) == sorted(CHALLENGES) == sorted(LOAD_BUTTONS)
    assert list(CHALLENGE_KINDS) == ["Play-count", "Variety", "Collection health", "Tools"]
    assert sorted(LOAD_BUTTONS.values()) == sorted(CHALLENGE_BUTTONS)
    assert PICKER_KEYS == ("ch_pick",)


def test_picker_shows_every_challenge_as_a_card(app):
    """One card per challenge, grouped by kind in order, each with its one-line rule;
    no Kind switch."""
    at = app
    picker = at.radio(key="ch_pick")
    ids = [c for group in CHALLENGE_KINDS.values() for c in group]
    assert picker.options == [f"{CHALLENGES[c][0]} {CHALLENGES[c][1]}" for c in ids]
    assert picker.value == "nxn"  # the first card until one is picked
    assert list(picker.proto.captions) == [CHALLENGES[c][2] for c in ids]
    assert not at.get("button_group")  # the Kind switch is gone
    assert "ch_kind" not in at.session_state


@pytest.mark.parametrize("cid", list(CHALLENGES))
def test_only_the_picked_challenge_runs(app, cid):
    at = app
    open_challenge(at, cid)
    buttons = {b.key for b in at.main.button}
    assert LOAD_BUTTONS[cid] in buttons
    assert not buttons & (set(LOAD_BUTTONS.values()) - {LOAD_BUTTONS[cid]})
    headings = [m.value for m in at.main.markdown if m.value.startswith("#### ")]
    assert headings == [f"#### {CHALLENGES[cid][1]}"]  # no emoji above the challenge


def test_settings_survive_switching_challenges(app):
    """A challenge's settings, and its Load, are still there after opening another one."""
    at = app
    click(at, "btn_hi")
    at.number_input(key="hi_target").set_value(3).run()
    at.selectbox(key="hi_set_scope").set_value("Owned only").run()
    before = main_output(at)
    open_challenge(at, "diversity")
    open_challenge(at, "nxn")
    at.number_input(key="nxn_n").set_value(3).run()
    open_challenge(at, "hindex")
    assert not at.exception, [e.value for e in at.exception]
    assert at.number_input(key="hi_target").value == 3
    assert at.selectbox(key="hi_set_scope").value == "Owned only"
    assert main_output(at) == before  # still loaded, same output
    open_challenge(at, "nxn")
    assert at.number_input(key="nxn_n").value == 3


def test_picked_card_survives_other_tabs_reruns(app):
    at = app
    open_challenge(at, "obg")
    at.run()
    assert at.radio(key="ch_pick").value == "obg"


def test_switching_through_every_loaded_challenge(app):
    """Every challenge loads, and reopens without an error once the others ran in between
    (Staircase and Favorite Designer hold data editors, which keep_challenge_state writes back too)."""
    at = app
    for cid in CHALLENGES:
        click(at, LOAD_BUTTONS[cid])
    for cid in CHALLENGES:
        open_challenge(at, cid)
        assert not at.error, (cid, [e.value for e in at.error])


def _walk(node):
    """The main area's elements in page order (expanders too, then their contents)."""
    for child in getattr(node, "children", {}).values():
        yield child
        yield from _walk(child)


def _parts(at):
    """Where each of the five parts first shows up on the page, by position."""
    seen = {}
    tab = [t for t in at.tabs if t.label == "Challenges"][0]
    els = list(_walk(tab))
    # the Guild footer (a divider, then its line) closes the tab after the challenge
    footer = [i for i, el in enumerate(els) if getattr(el, "type", "") == "markdown" and el.value == GUILD_LINE]
    assert footer == [len(els) - 1], "the Guild footer is not the tab's last element"
    els = els[:-2]
    for i, el in enumerate(els):
        t, label = getattr(el, "type", ""), getattr(el, "label", None)
        value = getattr(el, "value", None)
        if t == "markdown" and isinstance(value, str):
            if value.startswith("#### ") and "title" not in seen:
                seen["title"] = i
            elif 'class="score-strip"' in value:
                seen.setdefault("metrics", i)
        elif t == "expander" and label.startswith("Settings"):
            seen.setdefault("settings", i)
        elif t == "button" and getattr(el, "key", "") in LOAD_BUTTONS.values():
            seen.setdefault("load", i)
        elif t == "expander" and label == "BGG post":
            seen["post"] = i
            # nothing after the post box but its own contents
            seen["post_is_last"] = len(els) - i - 1 == len(list(_walk(el)))
    return seen


@pytest.mark.parametrize("cid", list(CHALLENGES))
def test_every_challenge_has_the_same_five_parts(monkeypatch, cid):
    """Title + one-line rule, Settings, (Load), metric row, results, BGG post, in that order."""
    monkeypatch.setattr(bgg_api, "get_xml", fake_with_expansion)
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    s = session()
    s["expansions"] = pd.DataFrame({"objectid": [EXP_ID], "name": ["Ra: Exp"], "year": ["2001"],
                                    "own": [True], "status": ["Owned"], "is_expansion": [True],
                                    "rating": [None], "numplays": [0]})
    for k, v in s.items():
        at.session_state[k] = v
    at.run()
    open_challenge(at, cid)
    rule = [m.value for m in at.main.markdown]
    title = f"#### {CHALLENGES[cid][1]}"
    assert rule[rule.index(title) + 1] == CHALLENGES[cid][2]  # the one-line rule
    if cid == "expansions":  # Ra (the expansion's base game) is played this year
        at.date_input(key="ex_set_start").set_value(dt.date(YEAR, 1, 1)).run()
    click(at, LOAD_BUTTONS[cid])
    p = _parts(at)
    assert {"title", "settings", "load", "metrics", "post"} <= set(p), (cid, p)
    assert p["title"] < p["settings"] < p["load"] < p["metrics"] < p["post"], (cid, p)
    assert p["post_is_last"], cid


# ── Footer: the Challenges Guild link ─────────────────────────────────────────
GUILD_LINE = "New to these challenges? [Join the BGG Challenges Guild](https://boardgamegeek.com/guild/3835)"


@pytest.mark.parametrize("cid", ["nxn", "byyear"])
def test_guild_footer_is_last_in_the_challenges_tab(app, cid):
    at = app
    open_challenge(at, cid)
    click(at, LOAD_BUTTONS[cid])
    tab = next(t for t in at.tabs if t.label == "Challenges")
    texts = [e.value for e in _walk(tab) if getattr(e, "type", "") == "markdown"]
    assert texts[-1] == GUILD_LINE


def test_guild_footer_shows_before_a_collection_is_loaded():
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT).run()
    assert not at.exception
    assert any(m.value == GUILD_LINE for m in at.markdown)


# ── Settings fold away after the first Load, with a summary label ─────────────
def _settings(at):
    return next(e for e in at.main.expander if e.label.startswith("Settings"))


def test_settings_collapse_after_load_with_summary(app):
    at = app
    show(at, "btn_obg")
    assert _settings(at).label == "Settings" and _settings(at).proto.expanded
    click(at, "btn_obg")
    exp = _settings(at)
    year = dt.date.today().year
    assert not exp.proto.expanded
    assert exp.label.startswith(f"Settings · {year} · "), exp.label
    # a changed setting shows in the label; the panel stays folded
    at.selectbox(key="obg_set_scope").set_value("All played games").run()
    assert "All played games" in _settings(at).label and not _settings(at).proto.expanded
    # switching away and back keeps it folded
    open_challenge(at, "nxn")
    open_challenge(at, "obg")
    assert not _settings(at).proto.expanded


def test_done_line_is_text_not_an_alert(app):
    """A finished goal is one green line, not an st.success box."""
    at = app
    click(at, "btn_mn")
    assert not at.main.success


def test_bgg_post_has_copy_button_then_secondary_download(app):
    """The BGG post leads with the Copy post button; Download .txt stays, as the secondary button."""
    at = app
    click(at, "btn_mn")
    post = next(e for e in at.main.expander if e.label == "BGG post")
    types = [getattr(e, "type", "") for e in _walk(post)]
    assert "bidi_component" in types, types
    assert types.index("bidi_component") < types.index("download_button")
    dl = [e for e in _walk(post) if getattr(e, "type", "") == "download_button"]
    assert dl and all(d.proto.type == "secondary" for d in dl)


def test_dates_read_year_month_day_with_slashes(app):
    """Every date picker shows YYYY/MM/DD, and so does the Old but Good table."""
    at = app
    seen = 0
    for cid in CHALLENGES:
        click(at, LOAD_BUTTONS[cid])
        for d in at.date_input:
            assert d.proto.format == "YYYY/MM/DD", (cid, d.label)
            seen += 1
    assert seen
    click(at, LOAD_BUTTONS["obg"])
    df = next(d.value for d in at.dataframe if "First play" in d.value.columns)
    assert df["First play"].str.match(r"^\d{4}/\d{2}/\d{2}$").all()
