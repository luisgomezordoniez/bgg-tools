import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_api import BGGAuthError, BGGError, MAX_TRIES, TIMEOUT, get_xml  # noqa: E402


class Resp:
    def __init__(self, status, body=b"<items/>"):
        self.status_code = status
        self.content = body


def fake_get(*responses):
    """A requests.get stand-in that returns/raises the given items in order."""
    calls = []
    seq = list(responses)

    def get(url, params=None, headers=None, timeout=None, **kw):
        calls.append({"url": url, "params": params, "headers": headers, "timeout": timeout, **kw})
        item = seq.pop(0)
        if isinstance(item, Exception):
            raise item
        return Resp(item) if isinstance(item, int) else item

    get.calls = calls
    return get


def run(get, **kw):
    sleeps = []
    out = get_xml("https://example.test/xmlapi2/plays", {"username": "x"}, get=get,
                  sleep=sleeps.append, **kw)
    return out, sleeps


def test_ok_returns_root_and_sends_timeout_and_token():
    get = fake_get(200)
    root, sleeps = run(get, token="abc")
    assert root.tag == "items"
    assert sleeps == []
    assert get.calls[0]["timeout"] == TIMEOUT
    assert get.calls[0]["headers"] == {"Authorization": "Bearer abc"}


def test_no_token_sends_no_header():
    get = fake_get(200)
    run(get)
    assert get.calls[0]["headers"] == {}


@pytest.mark.parametrize("status", [401, 403])
def test_auth_error_is_immediate(status):
    get = fake_get(status)
    with pytest.raises(BGGAuthError):
        run(get)
    assert len(get.calls) == 1


@pytest.mark.parametrize("status", [400, 404])
def test_empty_statuses_return_none(status):
    assert run(fake_get(status))[0] is None


def test_retries_then_succeeds():
    get = fake_get(202, 429, 503, requests.exceptions.Timeout("slow"), 200)
    root, sleeps = run(get)
    assert root is not None
    assert len(get.calls) == 5
    assert len(sleeps) == 4


def test_retries_are_capped_and_raise():
    get = fake_get(*([503] * 20))
    with pytest.raises(BGGError, match="after 6 tries"):
        run(get)
    assert len(get.calls) == MAX_TRIES == 6


def test_connection_errors_are_capped():
    get = fake_get(*([requests.exceptions.ConnectionError("down")] * 10))
    with pytest.raises(BGGError):
        run(get, max_tries=3)
    assert len(get.calls) == 3


def test_total_wait_is_bounded():
    _, sleeps = None, []
    get = fake_get(*([429] * 10))
    with pytest.raises(BGGError):
        get_xml("u/plays", {}, get=get, sleep=sleeps.append)
    assert len(sleeps) == MAX_TRIES - 1
    assert sum(sleeps) <= 5 * 60


def test_unexpected_status_raises_without_retry():
    get = fake_get(418)
    with pytest.raises(BGGError, match="418"):
        run(get)
    assert len(get.calls) == 1


# ── parse_thing_links ─────────────────────────────────────────────────────────
import xml.etree.ElementTree as ET  # noqa: E402

from bgg_api import parse_thing_links  # noqa: E402

THING_XML = """<items>
  <item type="boardgameexpansion" id="180341">
    <name type="primary" sortindex="1" value="Abyss: Kraken"/>
    <link type="boardgamecategory" id="1" value="Fantasy"/>
    <link type="boardgameexpansion" id="155987" value="Abyss" inbound="true"/>
    <link type="boardgameexpansion" id="232197" value="Abyss: Leviathan" inbound="true"/>
    <link type="boardgameexpansion" id="999" value="Kraken Promo"/>
  </item>
  <item type="boardgame" id="155987"><name type="primary" value="Abyss"/></item>
</items>"""


def test_parse_thing_links_reads_inbound_links():
    items = parse_thing_links(ET.fromstring(THING_XML))
    assert [(i["id"], i["type"], i["name"]) for i in items] == [
        (180341, "boardgameexpansion", "Abyss: Kraken"), (155987, "boardgame", "Abyss")]
    links = items[0]["links"]
    assert [(lk["id"], lk["inbound"]) for lk in links] == [(155987, True), (232197, True), (999, False)]
    assert items[1]["links"] == []


def test_parse_thing_links_none():
    assert parse_thing_links(None) == []
