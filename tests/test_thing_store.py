"""/thing details cached per game id, shared across users (24 h expiry)."""
import os
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bgg_api  # noqa: E402
from bgg_api import THING_TTL, ThingStore  # noqa: E402


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def item(i):
    return {"objectid": i, "name": f"g{i}", "year": 2000}


def test_lookup_put_and_expiry():
    clock = Clock()
    store = ThingStore(clock=clock)
    fresh, missing = store.lookup([3, 1, 2, 2])
    assert fresh == {} and missing == [1, 2, 3]
    store.put([1, 2, 3], [item(1), item(2)])  # BGG didn't return 3
    fresh, missing = store.lookup([1, 2, 3, 4])
    assert set(fresh) == {1, 2, 3} and fresh[3] is None and missing == [4]
    clock.t += THING_TTL - 1
    assert store.lookup([1])[1] == []
    clock.t += 1  # 24 h after the fetch
    assert store.lookup([1, 2])[1] == [1, 2]
    store.put([1], [item(1)])
    assert store.lookup([1, 2]) == ({1: item(1)}, [2])
    store.clear()
    assert len(store) == 0 and store.lookup([1])[1] == [1]


def test_empty():
    store = ThingStore()
    assert store.lookup([]) == ({}, [])
    store.put([], [])
    assert len(store) == 0


# ── Whole app: a second user sharing games makes fewer /thing requests ──────────
AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
from apptest_timeout import APP_TIMEOUT  # noqa: E402

USERS = {"store_user_a": list(range(91001, 91031)),        # 30 games → 2 requests
         "store_user_b": list(range(91011, 91041))}        # 20 shared + 10 new → 1 request


def collection_xml(ids, own=True):
    return "<items>" + "".join(
        f'<item objecttype="thing" objectid="{i}" subtype="boardgame" collid="{i}">'
        f'<name sortindex="1">g{i}</name><yearpublished>2020</yearpublished>'
        f'<status own="{int(own)}" prevowned="0" lastmodified="2024-01-01 00:00:00"/>'
        f'<numplays>1</numplays></item>' for i in ids) + "</items>"


def make_fake(calls):
    def fake(url, params, token="", **kw):
        if url.endswith("/collection"):
            if params.get("subtype") == "boardgameexpansion":
                return ET.fromstring("<items/>")
            return ET.fromstring(collection_xml(USERS[params["username"]]))
        if url.endswith("/plays"):
            return ET.fromstring('<plays total="0" page="1"/>')
        if url.endswith("/thing"):
            ids = [int(i) for i in str(params["id"]).split(",")]
            calls.append(ids)
            return ET.fromstring("<items>" + "".join(
                f'<item type="boardgame" id="{i}"><name type="primary" value="g{i}"/>'
                f'<yearpublished value="1990"/></item>' for i in ids) + "</items>")
        return None
    return fake


def test_second_user_sharing_games_makes_fewer_requests(monkeypatch):
    calls = []
    monkeypatch.setattr(bgg_api, "get_xml", make_fake(calls))
    monkeypatch.setenv("BGG_TOKEN", "test-token")
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    at.run()
    per_user = {}
    for user in USERS:
        calls.clear()
        at.text_input(key="sb_username").set_value(user).run()
        [b for b in at.button if "Load everything" in b.label][0].click().run()
        assert not at.exception, [e.value for e in at.exception]
        per_user[user] = [list(c) for c in calls]
        coll = at.session_state["collection"]
        assert set(coll["year_int"]) == {1990}  # every game got its /thing year
    a, b = per_user["store_user_a"], per_user["store_user_b"]
    assert len(a) == 2 and all(len(c) <= 20 for c in a)
    assert b == [list(range(91031, 91041))]  # only the 10 games user A didn't have
