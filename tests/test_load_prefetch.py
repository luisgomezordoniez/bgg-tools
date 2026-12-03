"""Load everything reads /thing for every owned and played game, so the slow
Challenges sub-tabs (Designers, Families / Categories / Mechanics, Centuries,
Through the Years, Old but Good) open without another BGG request."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
from apptest_timeout import APP_TIMEOUT  # noqa: E402
import bgg_api  # noqa: E402
from test_game_year import fake_get_xml  # noqa: E402
from challenge_nav import show  # noqa: E402


def test_load_everything_prefetches_details(monkeypatch):
    calls = []

    def counting(url, params, token="", **kw):
        calls.append((url.rsplit("/", 1)[-1], dict(params)))
        return fake_get_xml(url, params, token, **kw)

    monkeypatch.setattr(bgg_api, "get_xml", counting)
    monkeypatch.setenv("BGG_TOKEN", "test-token")
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    at.run()
    at.text_input(key="sb_username").set_value("fixture_prefetch").run()
    [b for b in at.button if "Load everything" in b.label][0].click().run()
    assert not at.exception, [e.value for e in at.exception]

    things = at.session_state["thing_details"]
    # owned 12, 42 + played-not-owned 50 + the expansion with a play (901)
    assert set(things["objectid"]) == {12, 42, 50, 901}
    # expansions without plays aren't prefetched; they keep the collection's year
    thing_ids = {int(i) for u, p in calls if u == "thing" for i in str(p["id"]).split(",")}
    assert 900 not in thing_ids
    exp = at.session_state["expansions"].set_index("objectid")
    assert exp.loc[900, "year"] == "2016"
    assert exp.loc[901, "year"] == "2017"  # /thing year, not the version's 2020
    extra = at.session_state["played_extra"]
    assert extra.set_index("objectid").loc[50, "year_int"] == 1999
    assert set(at.session_state["game_details"]["objectid"]) == {12, 42}
    assert any("details loaded" in m.value for m in at.sidebar.markdown)  # sidebar status note

    calls.clear()
    for btn in ["btn_fdz", "btn_fcm", "btn_centuries", "btn_tty", "btn_obg"]:
        show(at, btn)
        at.selectbox(key=f"{btn[4:] if btn != 'btn_centuries' else 'cen'}_set_scope").set_value(
            "All played games").run()
        at.button(key=btn).click().run()
        assert not at.exception, (btn, [e.value for e in at.exception])
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert [c for c in calls if c[0] == "thing"] == []


def test_slow_bgg_shows_a_clear_error(monkeypatch):
    """get_xml gave up (too slow): Load everything still finishes and says so in st.error."""
    import xml.etree.ElementTree as ET

    def slow(url, params, token="", **kw):
        if url.endswith("/collection"):
            if params.get("subtype") == "boardgameexpansion":
                return ET.fromstring("<items/>")
            return ET.fromstring(
                '<items><item objecttype="thing" objectid="95001" subtype="boardgame" collid="1">'
                '<name sortindex="1">Slowgame</name><yearpublished>2015</yearpublished>'
                '<status own="1" prevowned="0" lastmodified="2024-01-01 00:00:00"/>'
                '<numplays>0</numplays></item></items>')
        if url.endswith("/plays"):
            return ET.fromstring('<plays total="0" page="1"/>')
        raise bgg_api.BGGError("BGG was too slow to answer thing: 3 tries of up to 60 s each failed.")

    monkeypatch.setattr(bgg_api, "get_xml", slow)
    monkeypatch.setenv("BGG_TOKEN", "test-token")
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    at.run()
    at.text_input(key="sb_username").set_value("fixture_slow").run()
    [b for b in at.button if "Load everything" in b.label][0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    errors = [e.value for e in at.sidebar.error]
    assert any("1 of 1 game-detail request(s) to BGG failed" in e and "too slow" in e for e in errors), errors
    coll = at.session_state["collection"]
    assert coll["year"].tolist() == ["2015"]  # kept the collection's year
