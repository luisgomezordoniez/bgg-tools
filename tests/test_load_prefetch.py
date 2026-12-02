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
import bgg_api  # noqa: E402
from test_game_year import fake_get_xml  # noqa: E402


def test_load_everything_prefetches_details(monkeypatch):
    calls = []

    def counting(url, params, token="", **kw):
        calls.append((url.rsplit("/", 1)[-1], dict(params)))
        return fake_get_xml(url, params, token, **kw)

    monkeypatch.setattr(bgg_api, "get_xml", counting)
    monkeypatch.setenv("BGG_TOKEN", "test-token")
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60)
    at.run()
    at.text_input(key="sb_username").set_value("fixture_prefetch").run()
    [b for b in at.button if "Load everything" in b.label][0].click().run()
    assert not at.exception, [e.value for e in at.exception]

    things = at.session_state["thing_details"]
    assert set(things["objectid"]) == {12, 42, 50}  # owned 12, 42 + played-not-owned 50
    # owned expansions aren't prefetched; they keep the collection's year
    thing_ids = {int(i) for u, p in calls if u == "thing" for i in str(p["id"]).split(",")}
    assert 900 not in thing_ids
    assert at.session_state["expansions"].set_index("objectid").loc[900, "year"] == "2016"
    extra = at.session_state["played_extra"]
    assert extra.set_index("objectid").loc[50, "year_int"] == 1999
    assert set(at.session_state["game_details"]["objectid"]) == {12, 42}
    assert any("details loaded" in c.value for c in at.sidebar.caption)

    calls.clear()
    for btn in ["btn_fdz", "btn_fcm", "btn_centuries", "btn_tty", "btn_obg"]:
        at.selectbox(key=f"{btn[4:] if btn != 'btn_centuries' else 'cen'}_set_scope").set_value(
            "All played games").run()
        at.button(key=btn).click().run()
        assert not at.exception, (btn, [e.value for e in at.exception])
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert [c for c in calls if c[0] == "thing"] == []
