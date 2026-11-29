"""Small BGG XML API client with timeouts, capped retries and clear errors.

No Streamlit in here, so it can be tested with a fake ``get`` function
(see tests/test_bgg_api.py) and used from plain scripts.
"""
from __future__ import annotations

import logging
import time
import xml.etree.ElementTree as ET
from typing import Callable

import requests

log = logging.getLogger("bgg_api")

BGG_API = "https://boardgamegeek.com/xmlapi2"

# (connect, read) seconds for every request
TIMEOUT = (10, 30)
MAX_TRIES = 6
# Statuses worth retrying: 202 = BGG queued the request, 429 = rate limited, 5xx = server trouble
RETRY_STATUSES = {202, 429, 500, 502, 503, 504}
# Statuses that just mean "nothing here" for this request (bad id in a batch, unknown user…)
EMPTY_STATUSES = {400, 404}


class BGGError(RuntimeError):
    """A BGG request failed in a way the user needs to hear about."""


class BGGAuthError(BGGError):
    """BGG refused the request: the API token is missing, wrong or expired."""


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
) -> ET.Element | None:
    """GET a BGG XML API endpoint and return the parsed root element.

    * Returns ``None`` for 400/404 (callers treat it as "no data").
    * Raises ``BGGAuthError`` straight away on 401/403.
    * Retries 202/429/5xx, timeouts and connection errors with backoff,
      at most ``max_tries`` attempts in total, then raises ``BGGError``.
    """
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    endpoint = url.rsplit("/", 1)[-1]
    last = "no response"
    for attempt in range(max_tries):
        status = None
        try:
            resp = get(url, params=params, headers=headers, timeout=timeout)
            status = resp.status_code
            log.info("GET %s %s -> %s (try %d/%d)", endpoint, params, status, attempt + 1, max_tries)
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            last = f"{type(e).__name__}: {e}"
            log.warning("GET %s %s -> %s (try %d/%d)", endpoint, params, last, attempt + 1, max_tries)
        else:
            if status == 200:
                try:
                    return ET.fromstring(resp.content)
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

