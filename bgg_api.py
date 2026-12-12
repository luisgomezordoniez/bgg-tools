"""Small BGG XML API client with timeouts, capped retries and clear errors.

No Streamlit in here, so it can be tested with a fake ``get`` function
(see tests/test_bgg_api.py) and used from plain scripts.
"""
from __future__ import annotations

import logging
import threading
import time
import xml.etree.ElementTree as ET
from typing import Callable

import requests
import urllib3

log = logging.getLogger("bgg_api")

BGG_API = "https://boardgamegeek.com/xmlapi2"

# (connect, read) seconds for every request; the read timeout is the longest
# wait for the next bytes, so it also bounds how far an attempt can overrun REQUEST_DEADLINE
TIMEOUT = (10, 20)
MAX_TRIES = 6
# Overall seconds for one attempt (headers and the whole body)
REQUEST_DEADLINE = 60
# Attempts that run out of time / time out / can't connect: 1 + 2 retries
SLOW_TRIES = 3
# Statuses worth retrying: 202 = BGG queued the request, 429 = rate limited, 5xx = server trouble
RETRY_STATUSES = {202, 429, 500, 502, 503, 504}
# Statuses that just mean "nothing here" for this request (bad id in a batch, unknown user…)
EMPTY_STATUSES = {400, 404}


class BGGError(RuntimeError):
    """A BGG request failed in a way the user needs to hear about."""


class BGGAuthError(BGGError):
    """BGG refused the request: the API token is missing, wrong or expired."""


class TooSlow(Exception):
    """One attempt went past REQUEST_DEADLINE (internal; get_xml retries it)."""


def _read_body(resp, deadline_at: float, clock: Callable[[], float]) -> bytes:
    """The response body, read as it arrives, giving up at ``deadline_at``.

    Reads a streamed ``requests`` response piece by piece (``raw.read1``), so a
    server that drips bytes can't keep us past the deadline (by more than one
    read timeout). Plain stand-ins without ``raw`` just return ``content``."""
    raw = getattr(resp, "raw", None)
    if raw is None or not hasattr(raw, "read1"):
        if clock() > deadline_at:
            raise TooSlow()
        return resp.content
    buf = bytearray()
    try:
        while True:
            if clock() > deadline_at:
                raise TooSlow()
            chunk = raw.read1(65536, decode_content=True)
            if not chunk:
                return bytes(buf)
            buf += chunk
    except (requests.exceptions.RequestException, urllib3.exceptions.HTTPError, OSError) as e:
        # a read timeout or dropped connection mid-body: retried like any slow attempt
        raise requests.exceptions.ConnectionError(str(e)) from e
    finally:
        resp.close()


def backoff(attempt: int, status: int | None) -> float:
    """Seconds to wait before retry number ``attempt`` (0-based)."""
    if status == 202:          # queued: BGG usually needs a few seconds
        return min(2 + 2 * attempt, 10)
    if status == 429:          # rate limited: back off harder
        return min(5 * 2 ** attempt, 60)
    return min(2 * 2 ** attempt, 30)  # 5xx, timeouts, connection errors


def get_xml(
    url: str,
    params: dict,
    token: str = "",
    max_tries: int = MAX_TRIES,
    timeout=TIMEOUT,
    get: Callable = requests.get,
    sleep: Callable[[float], None] = time.sleep,
    deadline: float = REQUEST_DEADLINE,
    slow_tries: int = SLOW_TRIES,
    clock: Callable[[], float] = time.monotonic,
) -> ET.Element | None:
    """GET a BGG XML API endpoint and return the parsed root element.

    * Returns ``None`` for 400/404 (callers treat it as "no data").
    * Raises ``BGGAuthError`` straight away on 401/403.
    * Retries 202/429/5xx with backoff, at most ``max_tries`` attempts in total,
      then raises ``BGGError``.
    * Each attempt gets ``deadline`` seconds overall (connect, headers and the
      whole body; the read timeout alone restarts with every byte, so a slow
      drip could take many minutes). Attempts that run out of time, time out
      or can't connect are retried with backoff, at most ``slow_tries`` in
      total (1 + 2 retries), then ``BGGError`` says BGG is too slow.
    """
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    endpoint = url.rsplit("/", 1)[-1]
    last = "no response"
    slow = 0
    for attempt in range(max_tries):
        status = None
        started = clock()
        try:
            resp = get(url, params=params, headers=headers, timeout=timeout, stream=True)
            status = resp.status_code
            log.info("GET %s %s -> %s (try %d/%d)", endpoint, params, status, attempt + 1, max_tries)
            body = _read_body(resp, started + deadline, clock) if status == 200 else None
            if status != 200 and hasattr(resp, "close"):
                resp.close()
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout, TooSlow) as e:
            slow += 1
            status = None
            last = (f"no full answer within {deadline:.0f} s" if isinstance(e, TooSlow)
                    else f"{type(e).__name__}: {e}")
            log.warning("GET %s %s -> %s (try %d/%d)", endpoint, params, last, attempt + 1, max_tries)
            if slow >= slow_tries:
                raise BGGError(
                    f"BGG was too slow to answer {endpoint}: {slow} tries of up to {deadline:.0f} s each "
                    f"failed (last: {last}). BGG is probably overloaded: wait a few minutes and try again."
                ) from e
        else:
            if status == 200:
                try:
                    return ET.fromstring(body)
                except ET.ParseError as e:
                    raise BGGError(f"BGG sent a response that isn't valid XML ({e}).") from e
            if status in (401, 403):
                raise BGGAuthError(
                    f"BGG refused the request ({status}). The API token is missing, wrong or "
                    "expired: set BGG_TOKEN in .streamlit/secrets.toml or the environment. "
                    "Get one at https://boardgamegeek.com/applications"
                )
            if status in EMPTY_STATUSES:
                return None
            last = f"HTTP {status}"
            if status not in RETRY_STATUSES:
                raise BGGError(f"BGG answered {last} for {endpoint}.")
        if attempt + 1 < max_tries:
            wait = backoff(attempt, status)
            log.info("  retrying %s in %.0fs", endpoint, wait)
            sleep(wait)
    raise BGGError(
        f"BGG didn't answer {endpoint} after {max_tries} tries (last: {last}). "
        "It may be busy: wait a minute and try again."
    )


def parse_thing_links(root: ET.Element | None, link_type: str = "boardgameexpansion") -> list[dict]:
    """Read ``/thing`` items: id, type, primary name and their ``link_type`` links.

    Each item → ``{"id", "type", "name", "links": [{"id", "name", "inbound"}]}``.
    For an expansion, links with ``inbound="true"`` point at what it expands
    (its base game, or sometimes another expansion).
    """
    out = []
    if root is None:
        return out
    for item in root.findall("item"):
        name_el = item.find("name[@type='primary']")
        out.append({
            "id": int(item.attrib.get("id", 0)),
            "type": item.attrib.get("type", ""),
            "name": name_el.attrib.get("value", "") if name_el is not None else "",
            "links": [
                {"id": int(lnk.attrib.get("id", 0)), "name": lnk.attrib.get("value", ""),
                 "inbound": lnk.attrib.get("inbound", "") == "true"}
                for lnk in item.findall(f"link[@type='{link_type}']")
            ],
        })
    return out



# /thing accepts at most 20 ids per request (checked 2026-11-29: 30 ids → 400
# "Cannot load more than 20 items").
THING_BATCH = 20

# link types read by parse_thing_details → output key
THING_LINK_KEYS = {
    "boardgamemechanic": "mechanics",
    "boardgamecategory": "categories",
    "boardgamefamily": "families",
    "boardgamedesigner": "designers",
}


def _num(el, cast, default):
    if el is None:
        return default
    try:
        return cast(el.attrib.get("value", ""))
    except (ValueError, TypeError):
        return default


def parse_thing_details(root: ET.Element | None) -> list[dict]:
    """Read ``/thing?stats=1`` items into plain dicts (T20, T21).

    Each item → ``{"objectid", "type", "name", "year" (int or None), "rank"
    (overall boardgame rank, None when not ranked), "thumbnail", "avgweight",
    "baverage", "playingtime", "mechanics", "categories", "families",
    "designers"}``; the last four are lists of names (empty when the game has none).
    """
    out = []
    if root is None:
        return out
    for item in root.findall("item"):
        name_el = item.find("name[@type='primary']")
        thumb_el = item.find("thumbnail")
        year = _num(item.find("yearpublished"), int, None)
        rank_el = item.find("statistics/ratings/ranks/rank[@name='boardgame']")
        row = {
            "objectid": int(item.attrib.get("id", 0)),
            "type": item.attrib.get("type", ""),
            "name": name_el.attrib.get("value", "") if name_el is not None else "",
            "year": year if year else None,  # BGG uses 0 for "unknown"
            "rank": _num(rank_el, int, None),
            "thumbnail": thumb_el.text.strip() if thumb_el is not None and thumb_el.text else "",
            "avgweight": _num(item.find("statistics/ratings/averageweight"), float, 0.0),
            "baverage": _num(item.find("statistics/ratings/bayesaverage"), float, 0.0),
            "playingtime": _num(item.find("playingtime"), int, 0),
        }
        for key in THING_LINK_KEYS.values():
            row[key] = []
        for lnk in item.findall("link"):
            key = THING_LINK_KEYS.get(lnk.attrib.get("type", ""))
            if key:
                row[key].append(lnk.attrib.get("value", ""))
        out.append(row)
    return out



# How long a game's /thing details are kept (per game id, shared across users).
THING_TTL = 24 * 3600


class ThingStore:
    """``/thing`` details per game id, shared by every user and session.

    ``{objectid: (fetched_at, details or None)}``; ``None`` means BGG answered
    but didn't return that id (a bad or deleted id), so it isn't asked again
    until it expires. Entries older than ``ttl`` seconds count as missing.
    Thread-safe (Streamlit runs sessions in threads). No Streamlit in here.
    """

    def __init__(self, ttl: float = THING_TTL, clock: Callable[[], float] = time.time):
        self.ttl = ttl
        self.clock = clock
        self._items: dict[int, tuple[float, dict | None]] = {}
        self._lock = threading.Lock()

    def lookup(self, ids) -> tuple[dict[int, dict | None], list[int]]:
        """``(fresh, missing)``: fresh ``{id: details or None}`` and the sorted
        ids that are missing or expired."""
        now = self.clock()
        fresh, missing = {}, []
        with self._lock:
            for i in sorted({int(i) for i in ids}):
                hit = self._items.get(i)
                if hit is not None and now - hit[0] < self.ttl:
                    fresh[i] = hit[1]
                else:
                    missing.append(i)
        return fresh, missing

    def put(self, requested, items: list[dict]) -> None:
        """Store one answered request: ``items`` from ``parse_thing_details``;
        ids in ``requested`` that BGG didn't return are stored as ``None``."""
        now = self.clock()
        got = {int(it["objectid"]): it for it in items}
        with self._lock:
            for i in {int(i) for i in requested} | set(got):
                self._items[i] = (now, got.get(i))

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def __len__(self) -> int:
        return len(self._items)


def parse_user(root: ET.Element | None) -> dict | None:
    """``/user?name=`` → ``{"id", "name"}``, or None when BGG has no such user.

    BGG answers an unknown name with 200 and ``<user id="" name="">`` (sometimes
    with nothing at all), not with a 404."""
    if root is None:
        return None
    el = root if root.tag == "user" else root.find("user")
    if el is None:
        return None
    uid = (el.attrib.get("id") or "").strip()
    if not uid.isdigit() or int(uid) <= 0:
        return None
    return {"id": int(uid), "name": el.attrib.get("name", "")}
