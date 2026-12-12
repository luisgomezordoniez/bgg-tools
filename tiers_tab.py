"""The Tiers tab: pick a source, rank its games on the tier board, export or share.

Kept out of app.py, which calls ``render(api)`` inside its Tiers tab; ``api``
carries the app's BGG helpers (``fetch_game_details``, ``check_user``) so the
token never leaves the server. Logic in tierlist.py, the board in tier_board.py,
the PNG in tier_png.py. Rules: CHALLENGES.md § Tier list.

Boards live in ``st.session_state["tl_boards"]``: ``{storage_key: {"board", "n",
"ids"}}``. ``n`` counts the times Python replaced the board (the component's
``rev`` is ``"<storage_key>#<n>"``); edits come back from the component with the
rev they were made from and are kept only when it is still current.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import zlib

import pandas as pd
import streamlit as st

import tierlist as tl
from tier_board import tier_board

RANKS_MONTHLY_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ranks", "monthly")
SHARE_PARAM = "tl"

HOW_IT_WORKS = """
<div class="note-box">
  <strong>How it works:</strong> pick the games to rank, then drag each one into a tier. On a phone,
  tap a game and then a tier; with a keyboard, Tab to a game, Space picks it up, the arrows move it and
  Space drops it. The &times; on a game takes it off the list; <strong>Reset</strong> brings every game
  back. Click a tier's name to rename, recolour, move or delete it. Your list is saved in this browser.
  To add new plays, tick <strong>Refresh from BGG</strong> in the sidebar and click <strong>Load
  everything</strong>: your placements stay, new games join Not ranked. Then export it as a picture, a
  BGG post or text, or share a read-only link.
</div>
"""


@st.cache_data(show_spinner=False)
def _ranks_table(path: str, mtime: float) -> pd.DataFrame:
    return tl.read_ranks_table(path)


def latest_ranks() -> tuple[pd.DataFrame | None, str]:
    """The newest monthly snapshot and its date (YYYY-MM-DD), or ``(None, "")``."""
    if not os.path.isdir(RANKS_MONTHLY_DIR):
        return None, ""
    files = sorted(f for f in os.listdir(RANKS_MONTHLY_DIR) if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.csv", f))
    if not files:
        return None, ""
    path = os.path.join(RANKS_MONTHLY_DIR, files[-1])
    return _ranks_table(path, os.path.getmtime(path)), files[-1][:-4]


def _iso(d) -> str:
    return pd.Timestamp(d).strftime("%Y-%m-%d") if pd.notna(d) else ""


def games_info(df: pd.DataFrame) -> dict:
    """What the board shows for each game, keyed by id as a string."""
    out = {}
    for r in df.itertuples(index=False):
        rank = getattr(r, "rank", None)
        year = getattr(r, "year_int", None)
        out[str(int(r.objectid))] = {
            "n": str(r.name or f"Game {int(r.objectid)}"),
            "t": str(getattr(r, "thumbnail", "") or ""),
            "p": int(plays) if pd.notna(plays := getattr(r, "plays", 0)) else 0,
            "f": _iso(getattr(r, "first_play", None)), "l": _iso(getattr(r, "last_play", None)),
            "r": int(rank) if pd.notna(rank) else None,
            "y": int(year) if pd.notna(year) else None,
        }
    return out


def _with_details(df: pd.DataFrame, api) -> pd.DataFrame:
    """Fill name / cover / year / rank of ``df``'s games from ``/thing`` (cached per game)."""
    ids = [int(i) for i in df["objectid"]]
    if not ids:
        return df
    bar = st.progress(0, text="Fetching covers from BGG…") if len(ids) > 20 else None
    det = api.fetch_game_details(ids, progress=(lambda i, n: bar.progress(i / n, text=f"Game details {i}/{n}…"))
                                 if bar else None)
    if bar:
        bar.empty()
    if det is None or det.empty:
        return df
    per = det.drop_duplicates("objectid").set_index("objectid")
    out = df.copy()
    for col in ("name", "thumbnail", "year_int", "rank"):
        if col in per:
            new = out["objectid"].map(per[col].to_dict())
            has = new.notna() & (new.astype(str) != "")
            out[col] = (out[col].astype(object).where(~has, new) if col in out else new)
    return out


def _user_pool() -> pd.DataFrame | None:
    ss = st.session_state
    if "collection" not in ss:
        return None
    key = (id(ss.get("collection")), id(ss.get("expansions")), id(ss.get("all_plays")), id(ss.get("thing_details")))
    if ss.get("tl_pool_key") != key:
        ss["tl_pool"] = tl.game_pool(ss.get("collection"), ss.get("expansions"), ss.get("all_plays"),
                                     ss.get("thing_details"))
        ss["tl_pool_key"] = key
    return ss["tl_pool"]


def _board_for(storage_key: str, ids: list[int], title: str) -> dict:
    """The session's board for ``storage_key``, merged with the source's current ``ids``."""
    boards = st.session_state.setdefault("tl_boards", {})
    entry = boards.get(storage_key)
    if entry is None:
        entry = boards[storage_key] = {"board": tl.merge_board(None, ids, title), "n": 0, "ids": list(ids)}
    elif entry["ids"] != list(ids):  # reloaded or refreshed: keep placements, new games to the pool
        entry["board"] = tl.merge_board(entry["board"], ids)
        entry["ids"] = list(ids)
        entry["n"] += 1
    return entry


def _draw_board(storage_key: str, entry: dict, games: dict, key: str = "tl_board") -> dict:
    rev = f"{storage_key}#{entry['n']}"
    res = tier_board(entry["board"], games, rev, key=key, storage_key=storage_key,
                     restore=entry["n"] == 0)
    restored = getattr(res, "restored", None)
    sent = getattr(res, "board", None)
    if restored and entry["n"] == 0 and restored.get("key") == storage_key:
        try:
            entry["board"] = tl.merge_board(restored, entry["ids"])
            entry["n"] += 1
            st.rerun()
        except ValueError:
            pass
    if sent and sent.get("rev") == rev:
        try:
            entry["board"] = tl.clean_board(sent)
        except ValueError:
            pass
    return entry["board"]


def _shared_view(api, export) -> None:
    code = st.query_params.get(SHARE_PARAM, "")
    try:
        board = tl.decode_share(code)
    except ValueError as e:
        st.error(f"{e} Ask for the link again, or make your own tier list below.")
        return
    ids = tl.placed_ids(board)
    df = _with_details(pd.DataFrame({"objectid": ids, "name": "", "thumbnail": "",
                                     "year_int": float("nan"), "rank": float("nan")}), api)
    games = games_info(df)
    st.markdown(f"##### {board['title'] or 'Shared tier list'}")
    st.caption("A shared tier list: read-only. Click a game for its details.")
    tier_board(board, games, f"shared#{code[:32]}", key="tl_shared", readonly=True)
    export(board, games, "shared")
    if st.button("Close the shared list", key="tl_close_shared"):
        del st.query_params[SHARE_PARAM]
        st.rerun()


def render(api, export) -> None:
    """The whole tab. ``export(board, games, key)`` draws the export section."""
    st.markdown("### Tier list")
    st.markdown(HOW_IT_WORKS, unsafe_allow_html=True)
    if st.query_params.get(SHARE_PARAM):
        _shared_view(api, export)
        st.markdown("##### Make your own")

    ss = st.session_state
    username = ss.get("username", "")
    src = st.selectbox("Games to rank", tl.SOURCES, key="tl_source")
    pool = _user_pool()
    params: list = []

    if src in tl.USER_SOURCES:
        if pool is None:
            st.info("Enter your BGG username in the sidebar and click **Load everything** to rank your own games. "
                    "BGG Top N and Games by year published work without it.")
            return
        if ss.get("user_known") is False:
            st.error(f"BGG has no user named **{username}**. Check the spelling in the sidebar and load again.")
            return
        if ss.get("collection") is not None and ss["collection"].empty and pool.empty:
            st.warning(f"BGG sent an empty collection for **{username}**. If you have games on BGG, check that "
                       "your collection isn't empty or hidden, then load again.")
            return
        start = end = None
        if src == tl.SRC_FIRST:
            if ss.get("all_plays") is None:
                st.warning("Your play history didn't load, so first plays aren't known. Load everything again.")
                return
            c1, c2 = st.columns(2)
            today = dt.date.today()
            start = c1.date_input("First played from", dt.date(today.year, 1, 1), key="tl_from", format="YYYY/MM/DD")
            end = c2.date_input("First played to", today, key="tl_to", format="YYYY/MM/DD")
            if start > end:
                start, end = end, start
            params += [str(start), str(end)]
        base = tl.user_source(pool, src, ss.get("all_plays"), start, end)
        with st.expander("Options", expanded=False):
            c1, c2 = st.columns(2)
            inc_exp = c1.checkbox("Include expansions", value=False, key="tl_exp")
            min_plays = c2.number_input("Minimum plays", min_value=0, value=0, step=1, key="tl_min_plays",
                                        help="Lifetime logged plays.")
            years = None
            if st.checkbox("Only games published in some years", value=False, key="tl_years_on"):
                known = base["year_int"].dropna()
                lo_d = int(known.min()) if len(known) else 1900
                hi_d = int(known.max()) if len(known) else today_year()
                c1, c2 = st.columns(2)
                y0 = c1.number_input("Published from", 0, 2100, lo_d, key="tl_y0")
                y1 = c2.number_input("Published to", 0, 2100, hi_d, key="tl_y1")
                years = (min(y0, y1), max(y0, y1))
            designers = st.multiselect("Designers", tl.designer_options(base), key="tl_designers",
                                       placeholder="Any designer",
                                       help="Keep games by any of these designers.")
        games_df = tl.filter_games(base, inc_exp, int(min_plays), years, designers)
        params += [inc_exp, int(min_plays), years, tuple(designers)]
        if games_df.empty:
            if src == tl.SRC_FIRST:
                st.warning(f"No game was first played between {start:%Y/%m/%d} and {end:%Y/%m/%d}"
                           + (" with these options." if len(base) else "."))
            elif src == tl.SRC_PLAYED and not len(base):
                st.warning(f"**{username}** has no plays logged on BGG.")
            elif src == tl.SRC_OWNED and not len(base):
                st.warning(f"**{username}** has no games marked as owned on BGG.")
            else:
                st.warning("No games match these options.")
            return
        title_default = {tl.SRC_COLLECTION: "My collection", tl.SRC_OWNED: "Games I own",
                         tl.SRC_PLAYED: "Games I've played",
                         tl.SRC_FIRST: f"New to me {start:%Y/%m/%d} to {end:%Y/%m/%d}" if start else ""}[src]
    else:
        ranks, snap = latest_ranks()
        if ranks is None:
            st.error("No rank snapshot in data/ranks/monthly yet. It is added on the 1st of each month by "
                     "scripts/fetch_rank_snapshot.py.")
            return
        c1, c2, c3 = st.columns(3)
        n = c1.selectbox("How many", tl.TOP_SIZES, index=1, key="tl_top_n")
        if src == tl.SRC_TOP:
            picked = tl.top_n(ranks, n)
            title_default = f"BGG Top {n}"
            params += [n]
        else:
            this = today_year()
            y0 = c2.number_input("Published from", 1900, this, this - 1, key="tl_by_y0")
            y1 = c3.number_input("Published to", 1900, this, this - 1, key="tl_by_y1")
            y0, y1 = min(y0, y1), max(y0, y1)
            picked = tl.by_year(ranks, y0, y1, n)
            title_default = f"Best of {y0}" if y0 == y1 else f"Best of {y0} to {y1}"
            params += [n, y0, y1]
            if picked.empty:
                st.warning(f"No ranked game was published {'in ' + str(y0) if y0 == y1 else f'from {y0} to {y1}'}.")
                return
        st.caption(f"Ranks from BGG's ranking on {snap.replace('-', '/')}; a new snapshot is added on the "
                   "1st of each month. Unranked games aren't included.")
        games_df = picked.assign(thumbnail="")
        if pool is not None and not pool.empty:  # your plays on the cards
            mine = pool.set_index("objectid")
            for col in ("plays", "first_play", "last_play"):
                games_df[col] = games_df["objectid"].map(mine[col].to_dict())
        games_df = _with_details(games_df, api)

    storage_key = "|".join([username if src in tl.USER_SOURCES else "bgg", src] + [str(p) for p in params])
    ids = [int(i) for i in games_df["objectid"]]
    entry = _board_for(storage_key, ids, title_default)
    games = games_info(games_df)
    title = st.text_input("Title", value=entry["board"].get("title") or title_default, key=f"tl_title_{zlib.crc32(storage_key.encode())}",
                          max_chars=tl.MAX_TITLE)
    st.caption(f"{len(ids)} games. Your tier list is saved in this browser only.")
    entry["board"]["title"] = title
    board = _draw_board(storage_key, entry, games)
    board["title"] = title
    export(board, games, "own")


def today_year() -> int:
    return dt.date.today().year


# ── Export and share ───────────────────────────────────────────────────────────
COVER_HOSTS = ("cf.geekdo-images.com",)


@st.cache_data(ttl=7 * 24 * 3600, max_entries=5000, show_spinner=False)
def cover_bytes(url: str) -> bytes | None:
    """A BGG cover image, fetched by the server for the PNG and kept for a week.
    Only BGG's image host is fetched."""
    from urllib.parse import urlparse

    import requests
    if urlparse(url).hostname not in COVER_HOSTS:
        return None
    try:
        r = requests.get(url, timeout=(5, 15))
    except requests.RequestException:
        return None
    return r.content if r.status_code == 200 and len(r.content) < 3_000_000 else None


def share_url(board: dict) -> str:
    base = ""
    try:
        base = (st.context.url or "").split("?")[0]
    except Exception:  # noqa: BLE001 — no browser context (tests)
        base = ""
    return f"{base}?{SHARE_PARAM}={tl.encode_share(board)}"


def _safe_name(title: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", title or "tier_list").strip("_").lower()[:60] or "tier_list"


def export_section(board: dict, games: dict, key: str) -> None:
    """A PNG, a BGG post, text and (for your own list) a share link, in that order."""
    from copy_button import copy_button
    from tier_png import render_png

    names = {int(k): v["n"] for k, v in games.items()}
    st.markdown("##### Export and share")
    placed = len(tl.placed_ids(board))
    if not placed:
        st.caption("Put some games in tiers to export or share the list.")
        return
    with st.expander("Picture (PNG)"):
        dark = st.radio("Background", ["Light", "Dark"], horizontal=True, key=f"tl_{key}_png_bg") == "Dark"
        sig = (tl.encode_share(board), dark)
        cache = st.session_state.setdefault("tl_png", {})
        if st.button("Make the picture", key=f"tl_{key}_png"):
            with st.spinner("Drawing the tier list with its covers…"):
                cache.clear()
                cache[sig] = render_png(board, games, fetch=cover_bytes, dark=dark)
        if sig in cache:
            st.image(cache[sig])
            st.download_button("Download PNG", cache[sig], file_name=f"{_safe_name(board.get('title'))}.png",
                               mime="image/png", key=f"tl_{key}_png_dl", on_click="ignore")
        elif cache:
            st.caption("The list or the background changed since the last picture: make it again.")
    with st.expander("BGG post"):
        links = st.checkbox("Game names as BGG links", value=True, key=f"tl_{key}_links",
                            help="On: [thing=ID][/thing], which BGG shows as the game's name. Off: plain names.")
        post = tl.board_bbcode(board, names, links=links)
        copy_button(post, key=f"tl_{key}_copy_post", label="Copy BGG post")
        st.code(post, language=None, wrap_lines=True)
    with st.expander("Text"):
        text = tl.board_text(board, names)
        copy_button(text, key=f"tl_{key}_copy_text", label="Copy text")
        st.code(text, language=None, wrap_lines=True)
    if key != "shared":
        with st.expander("Share link"):
            st.caption("Anyone with this link sees your tiers (read-only). The list is inside the link: "
                       "nothing is stored anywhere.")
            url = share_url(board)
            copy_button(url, key=f"tl_{key}_copy_link", label="Copy link")
            st.code(url, language=None, wrap_lines=True)
