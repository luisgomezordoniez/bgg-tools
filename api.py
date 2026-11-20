"""
api.py — BGG XML API v2 helpers for BGG Tools.

All heavy fetches are cached with @st.cache_data so re-runs within a
session are instant. Call .clear() on the cached functions when you
want a forced refresh.
"""
import os
import time
import xml.etree.ElementTree as ET

import pandas as pd
import requests
import streamlit as st

BGG_API = "https://boardgamegeek.com/xmlapi2"


def get_headers() -> dict:
    token = st.session_state.get("api_token", "") or os.environ.get("BGG_TOKEN", "")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def _get_xml(url: str, params: dict, retries: int = 8) -> ET.Element | None:
    """GET with exponential back-off; returns parsed XML root or None."""
    for attempt in range(retries):
        try:
            resp = requests.get(url, params=params, headers=get_headers(), timeout=20)
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
            time.sleep(min(3 * 2 ** attempt, 30))
            continue
        if resp.status_code == 200:
            return ET.fromstring(resp.content)
        if resp.status_code == 202:
            # BGG queued the request — needs progressively longer waits for large collections
            time.sleep(3 + attempt * 2)
            continue
        if resp.status_code == 429:
            time.sleep(min(5 * 2 ** attempt, 60))
            continue
        if resp.status_code in (500, 502, 503, 504):
            time.sleep(min(3 * 2 ** attempt, 30))
            continue
        if resp.status_code == 400:
            return None
        time.sleep(min(3 * 2 ** attempt, 30))
    return None


@st.cache_data(show_spinner=False)
def fetch_collection(username: str) -> pd.DataFrame:
    """Fetch a user's BGG collection including status, ratings, plays and rank."""
    root = _get_xml(
        f"{BGG_API}/collection",
        {"username": username, "stats": 1, "excludesubtype": "boardgameexpansion"},
    )
    if root is None:
        return pd.DataFrame(columns=[
            "objectid", "name", "year", "rating", "numplays",
            "status", "thumbnail", "last_modified", "date_acquired",
        ])

    rows = []
    for item in root.findall("item"):
        status_el  = item.find("status")
        own        = status_el.attrib.get("own", "0") == "1"        if status_el is not None else False
        prev_owned = status_el.attrib.get("prevowned", "0") == "1"  if status_el is not None else False
        last_mod   = status_el.attrib.get("lastmodified", "")       if status_el is not None else ""

        name_el = item.find("name")
        name    = name_el.text.strip() if name_el is not None and name_el.text else ""

        year_el = item.find("yearpublished")
        year    = year_el.text.strip() if year_el is not None and year_el.text else ""

        thumb_el  = item.find("thumbnail")
        thumbnail = thumb_el.text.strip() if thumb_el is not None and thumb_el.text else ""

        rating_el = item.find(".//stats/rating")
        if rating_el is None:
            rating_el = item.find(".//rating")
        user_rating = None
        if rating_el is not None:
            r = rating_el.attrib.get("value", "N/A")
            try:
                user_rating = float(r) if r not in ("N/A", "", "0") else None
            except (ValueError, TypeError):
                user_rating = None

        numplays_el = item.find("numplays")
        try:
            numplays = int(numplays_el.text) if numplays_el is not None and numplays_el.text else 0
        except (ValueError, TypeError):
            numplays = 0

        rank = None
        for rank_el in item.findall(".//rank"):
            if rank_el.attrib.get("name") == "boardgame":
                try:
                    rank = int(rank_el.attrib.get("value", ""))
                except (ValueError, TypeError):
                    rank = None
                break

        if own:
            status = "Owned"
        elif prev_owned:
            status = "Prev. owned"
        else:
            status = "—"

        rows.append({
            "objectid":      int(item.attrib.get("objectid", 0)),
            "name":          name,
            "year":          year,
            "rating":        user_rating,
            "numplays":      numplays,
            "status":        status,
            "thumbnail":     thumbnail,
            "last_modified": last_mod,
            "own":           own,
            "rank":          rank,
        })

    if not rows:
        return pd.DataFrame(columns=[
            "objectid", "name", "year", "rating", "numplays",
            "status", "thumbnail", "last_modified", "own",
        ])

    df = pd.DataFrame(rows)
    df = df[
        (df["own"]) |
        (df["status"] == "Prev. owned") |
        (df["rating"].notna()) |
        (df["numplays"] > 0)
    ]
    df["last_modified_dt"] = pd.to_datetime(df["last_modified"], errors="coerce")
    df["year_int"]         = pd.to_numeric(df["year"], errors="coerce")
    return df.sort_values("name").reset_index(drop=True)


def _fetch_game_details_uncached(game_ids: tuple) -> pd.DataFrame:
    """Fetch name, year, mechanics, weight, rating, thumbnail for a list of game IDs."""
    chunk_size   = 50
    all_rows     = []
    failed_chunks = 0
    ids_list     = [gid for gid in game_ids if isinstance(gid, int) and gid > 0]
    total_chunks = max(1, (len(ids_list) + chunk_size - 1) // chunk_size)

    for i in range(0, len(ids_list), chunk_size):
        if i > 0:
            time.sleep(1.5)
        chunk = ids_list[i : i + chunk_size]
        root  = _get_xml(f"{BGG_API}/thing", {"id": ",".join(map(str, chunk)), "stats": 1})
        if root is None:
            failed_chunks += 1
            continue

        for item in root.findall("item"):
            gid     = int(item.attrib.get("id", 0))
            name_el = item.find("name[@type='primary']")
            name    = name_el.attrib.get("value", "") if name_el is not None else ""

            year_el = item.find("yearpublished")
            year    = year_el.attrib.get("value", "") if year_el is not None else ""

            thumb_el  = item.find("thumbnail")
            thumbnail = thumb_el.text.strip() if thumb_el is not None and thumb_el.text else ""

            weight_el  = item.find("statistics/ratings/averageweight")
            avg_weight = float(weight_el.attrib.get("value", 0)) if weight_el is not None else 0.0

            bavg_el  = item.find("statistics/ratings/bayesaverage")
            baverage = float(bavg_el.attrib.get("value", 0)) if bavg_el is not None else 0.0

            playtime_el = item.find("playingtime")
            playtime    = int(playtime_el.attrib.get("value", 0)) if playtime_el is not None else 0

            mechanics = [
                lnk.attrib.get("value", "")
                for lnk in item.findall("link[@type='boardgamemechanic']")
            ]
            if not mechanics:
                mechanics = [""]

            for mech in mechanics:
                all_rows.append({
                    "objectid":    gid,
                    "name":        name,
                    "year":        year,
                    "thumbnail":   thumbnail,
                    "avgweight":   avg_weight,
                    "baverage":    baverage,
                    "playingtime": playtime,
                    "mechanic":    mech,
                })

    if failed_chunks == total_chunks:
        st.warning(
            f"⚠️ BGG returned no data for all {total_chunks} request(s). "
            "This usually means rate limiting — wait 30 seconds and try again."
        )
        return pd.DataFrame(columns=[
            "objectid", "name", "year", "thumbnail",
            "avgweight", "baverage", "playingtime", "mechanic",
        ])

    return pd.DataFrame(all_rows) if all_rows else pd.DataFrame(columns=[
        "objectid", "name", "year", "thumbnail",
        "avgweight", "baverage", "playingtime", "mechanic",
    ])


@st.cache_data(show_spinner=False)
def fetch_game_details(game_ids: tuple) -> pd.DataFrame:
    return _fetch_game_details_uncached(game_ids)


@st.cache_data(show_spinner=False)
def fetch_plays(username: str, start_date: str = "", end_date: str = "") -> pd.DataFrame:
    """Fetch all logged plays for a user (paginates automatically)."""
    all_rows = []
    page     = 1

    while True:
        params: dict = {"username": username, "subtype": "boardgame", "page": page}
        if start_date:
            params["mindate"] = start_date
        if end_date:
            params["maxdate"] = end_date

        root = _get_xml(f"{BGG_API}/plays", params)
        if root is None:
            break

        plays = root.findall("play")
        if not plays:
            break

        for play in plays:
            date_str = play.attrib.get("date", "")
            try:
                quantity = int(play.attrib.get("quantity", 1))
            except (ValueError, TypeError):
                quantity = 1

            item_el = play.find("item")
            if item_el is None:
                continue
            objectid  = int(item_el.attrib.get("objectid", 0))
            game_name = item_el.attrib.get("name", "")

            for _ in range(quantity):
                all_rows.append({
                    "date":      date_str,
                    "objectid":  objectid,
                    "game_name": game_name,
                })

        try:
            total = int(root.attrib.get("total", 0))
        except (ValueError, TypeError):
            total = 0
        if page * 100 >= total:
            break

        page += 1
        time.sleep(1.0)

    if not all_rows:
        return pd.DataFrame(columns=["date", "objectid", "game_name"])

    df = pd.DataFrame(all_rows)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df.dropna(subset=["date"]).reset_index(drop=True)
