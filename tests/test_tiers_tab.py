"""The Tiers tab in the running app (AppTest, fixture data, no BGG calls) and its PNG."""
import io
import os
import sys

import pytest
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
from apptest_timeout import APP_TIMEOUT  # noqa: E402
import bgg_api  # noqa: E402
import tierlist as tl  # noqa: E402
from test_app_tabs import fake_get_xml, session  # noqa: E402
from tier_png import render_png  # noqa: E402
from bgg_logic import details_frame  # noqa: E402
from test_app_tabs import GAMES, YEAR  # noqa: E402


def thing_details():
    """What Load everything keeps in session_state["thing_details"] (designers etc.)."""
    return details_frame(bgg_api.parse_thing_details(fake_get_xml("x/thing", {"id": ",".join(map(str, GAMES))})))


def start(monkeypatch, query=None, **extra):
    monkeypatch.setattr(bgg_api, "get_xml", fake_get_xml)
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    for k, v in {**session(), "thing_details": thing_details(), **extra}.items():
        at.session_state[k] = v
    if query:
        at.query_params.update(query)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def pick(at, source):
    at.selectbox(key="tl_source").set_value(source).run()
    assert not at.exception, [e.value for e in at.exception]
    assert not [e for e in at.error if "tier list" in e.value], [e.value for e in at.error]


def caption_count(at) -> int:
    for c in at.caption:
        if "games. Your tier list is saved" in c.value:
            return int(c.value.split()[0])
    raise AssertionError("no game count shown")


def test_every_source(monkeypatch):
    at = start(monkeypatch)
    expected = {tl.SRC_COLLECTION: 4, tl.SRC_OWNED: 4, tl.SRC_PLAYED: 5, tl.SRC_TOP: 50, tl.SRC_YEAR: 50}
    for src, n in expected.items():
        pick(at, src)
        assert caption_count(at) == n, src
    pick(at, tl.SRC_TOP)
    assert any("1st of each month" in c.value for c in at.caption)  # the snapshot note


def test_first_played_range(monkeypatch):
    import datetime as dt
    at = start(monkeypatch)
    pick(at, tl.SRC_FIRST)
    at.date_input(key="tl_from").set_value(dt.date(YEAR, 1, 1)).run()
    at.date_input(key="tl_to").set_value(dt.date(YEAR, 2, 28)).run()
    assert caption_count(at) == 2  # Ra (Jan 5), Azul (Feb 1); T&E was first played last year
    at.date_input(key="tl_from").set_value(dt.date(2020, 1, 1)).run()
    at.date_input(key="tl_to").set_value(dt.date(2020, 12, 31)).run()
    assert any("No game was first played between 2020/01/01 and 2020/12/31" in w.value for w in at.warning)


def test_options_filter(monkeypatch):
    at = start(monkeypatch)
    pick(at, tl.SRC_PLAYED)
    at.multiselect(key="tl_designers").set_value(["Reiner Knizia"]).run()
    assert caption_count(at) == 3  # Ra, T&E, Lost Cities
    at.number_input(key="tl_min_plays").set_value(2).run()
    assert any("No games match" in w.value for w in at.warning)


def test_unknown_user(monkeypatch):
    at = start(monkeypatch, user_known=False)
    assert any("BGG has no user named" in e.value for e in at.error)


def test_without_a_username(monkeypatch):
    monkeypatch.setattr(bgg_api, "get_xml", fake_get_xml)
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    at.run()
    assert any("rank your own games" in i.value for i in at.info)
    pick(at, tl.SRC_TOP)
    assert caption_count(at) == 50


def test_exports_and_shared_view(monkeypatch):
    board = tl.default_board([], "Knizia ranked")
    board["tiers"][0]["items"] = [12]
    board["tiers"][1]["items"] = [42, 50]
    code = tl.encode_share(board)
    at = start(monkeypatch, query={"tl": code})
    labels = [e.label for e in at.expander]
    assert labels.index("Picture (PNG)") < labels.index("BGG post") < labels.index("Text")
    assert any(m.value == "##### Knizia ranked" for m in at.markdown)
    codes = [c.value for c in at.code]
    assert "Knizia ranked\nS: Ra\nA: Tigris & Euphrates, Lost Cities\nB: \nC: \nD: \nF: " in codes
    assert any("[thing=12][/thing]" in c for c in codes)
    at.button(key="tl_shared_png").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.get("download_button")  # Download PNG
    at.button(key="tl_close_shared").click().run()
    assert "tl" not in at.query_params


def test_damaged_share_link(monkeypatch):
    at = start(monkeypatch, query={"tl": "not-a-list"})
    assert any("damaged or incomplete" in e.value for e in at.error)


def _jpeg(color):
    buf = io.BytesIO()
    Image.new("RGB", (200, 150), color).save(buf, format="JPEG")
    return buf.getvalue()


def test_render_png():
    board = tl.default_board([], "A very long title " * 10)
    board["tiers"][0]["items"] = list(range(1, 25))  # wraps onto a second row
    board["tiers"][2]["items"] = [99]
    board["tiers"][3]["name"] = "A tier with a long name"
    board["tiers"][5]["color"] = "#1f3a5f"
    games = {str(i): {"n": f"Game number {i}", "t": f"https://cf.geekdo-images.com/{i}.jpg" if i % 2 else ""}
             for i in range(1, 25)}
    games["99"] = {"n": "Averyveryverylongsinglewordgamename", "t": "https://cf.geekdo-images.com/bad.jpg"}
    fetched = []

    def fetch(url):
        fetched.append(url)
        return b"not an image" if "bad" in url else _jpeg("red")
    import tier_png as tp
    png = render_png(board, games, fetch)
    im = Image.open(io.BytesIO(png))
    assert im.format == "PNG" and im.size[0] == tp.WIDTH * tp.SCALE and im.size[1] > 1200
    assert len(fetched) == 13
    top = tp.MARGIN + round(1.35 * tp.BASE * 1.2) + 14 + 2
    x = tp.MARGIN + 2 + tp.LABEL_W + 2 + tp.PAD + 20   # inside the first cover of tier S
    r, g, b = im.getpixel((x * tp.SCALE, (top + tp.PAD + 20) * tp.SCALE))[:3]
    assert r > 240 and g < 15 and b < 15
    assert im.getpixel((5, 5))[:3] == (255, 255, 255)
    dark = Image.open(io.BytesIO(render_png(board, games, fetch, dark=True)))
    assert dark.getpixel((5, 5))[:3] == (0x16, 0x19, 0x1f)  # the app's dark paper
    assert render_png(tl.default_board(), {}, None)[:8] == b"\x89PNG\r\n\x1a\n"


def test_load_stops_for_an_unknown_user(monkeypatch):
    import xml.etree.ElementTree as ET
    calls = []

    def fake(url, params, token="", **kw):
        calls.append(url.rsplit("/", 1)[-1])
        return ET.fromstring('<user id="" name=""/>') if url.endswith("/user") else None
    monkeypatch.setattr(bgg_api, "get_xml", fake)
    monkeypatch.setenv("BGG_TOKEN", "test-token")
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=APP_TIMEOUT)
    at.run()
    at.text_input(key="sb_username").set_value("nosuchuser123").run()
    next(b for b in at.sidebar.button if b.label == "Load everything").click().run()
    assert any("BGG has no user named **nosuchuser123**" in e.value for e in at.error)
    assert calls == ["user"]  # the collection and plays aren't asked for
