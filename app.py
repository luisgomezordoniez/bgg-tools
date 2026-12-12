import contextlib
import re

import streamlit as st
import requests
import xml.etree.ElementTree as ET
import pandas as pd
import time
import os
import plotly.express as px
import plotly.graph_objects as go
import datetime as dt
from theme_css import theme_css
from challenge_list import CHALLENGES, CHALLENGE_KINDS, PICKER_KEYS, challenge_of_key
from copy_button import copy_button
import tiers_tab

from bgg_api import (
    BGGError, BGGAuthError, get_xml as bgg_get_xml, parse_thing_links,
    parse_thing_details, THING_BATCH, ThingStore, parse_user,
)
from bgg_logic import (
    SCOPES, SCOPE_OWNED, SCOPE_COLLECTION, SCOPE_PLAYED, SCOPE_RATED,
    plays_in_period, counts_in_period, counts_at, apply_exclusions, top_per_group,
    safe_corr, taste_label,
    games_in_scope as _games_in_scope,
    filter_by_play_count, plays_problem, map_counts,
    milestones_in_period, closest_to_targets,
    FIVE_AND_DIME_LEVELS, FD_OBSESSED, FD_CUSTOM, five_and_dime_goal,
    FD_BADGES, FD_BADGE_LEGEND, build_five_and_dime_post,
    NXN_AUTO, NXN_DECLARED, nxn_progress, nxn_summary, build_nxn_post,
    SC_MODES, SC_CASUAL, SC_INTERMEDIATE, SC_ANTITHETICAL,
    staircase_progress, staircase_summary, staircase_total, largest_staircase,
    build_staircase_post, lifetime_staircase, build_lifetime_staircase_post,
    h_index, h_index_plan, build_h_index_post,
    DIV_RESTRICTIONS, diversity_games, diversity_filter, cumulative_distinct, diversity_levels,
    build_diversity_post,
    MN_ZERO, MN_FIXED, MN_CHECKPOINTS, magic_number, magic_checkpoint, build_magic_number_post,
    first_play_dates,
    DEEP_DIVE_LEVELS, DD_CUSTOM, deep_dive, deep_dive_totals, deep_dive_goal, build_deep_dive_post,
    expansion_base_links, expansions_challenge,
    details_frame, unowned_played_ids, played_extra_games, apply_thing_years,
    RANKS_LIVE, RANKS_JAN1, snapshot_date, read_rank_snapshot, apply_rank_snapshot,
    BAND_KINDS, BAND_MILLENNIA, rank_bands, centuries_progress, centuries_summary,
    build_centuries_post, EXPANSION_LEVELS, expansions_played, build_expansions_post,
    CAL_BADGES, CAL_BADGE_LEGEND, play_calendar_days, play_calendar_goal, build_play_calendar_post,
    play_purge_list, build_play_purge_post, purge_cutoff as purge_cutoff_date,
    default_challenge_year, play_streaks, build_played_each_year_post,
    FCM_KINDS, FCM_LEVELS, FCM_CAP, FCM_META_FAMILIES, drop_meta_families,
    game_links, fcm_challenge, fcm_summary, fcm_games, build_fcm_post,
    through_the_years, build_through_the_years_post, OLD_BUT_GOOD_LEVELS, old_but_good,
    build_old_but_good_post,
    DESIGNER_LEVELS, FDZ_EACH, FDZ_ALL, designer_options, designer_progress, designer_summary,
    build_designer_post, STAR, NOSTAR,
)

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="BGG Tools",
    page_icon="🎲",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Theme ──────────────────────────────────────────────────────────────────────
# "The Score Pad": progress kept the way a game table keeps score. Streamlit's own
# widgets take their colours from .streamlit/config.toml ([theme.light] /
# [theme.dark]); these palettes mirror it for the HTML and Plotly charts drawn
# here. Roles:
#   accent  pen blue — entries that count: primary buttons, in-target bars, done cells
#   need    score red — only plays / games still needed
#   friend  ochre — the second person in Compatibility
#   empty   cells and bars that don't count (yet)
#   rule    the score-box lines; head = header-cell fill
#
# Streamlit does not rerun the script when the visitor switches light/dark, so
# nothing here may depend on the active mode: HTML colours are CSS light-dark()
# pairs (INK) that the browser resolves from the .stApp color-scheme Streamlit
# sets, and charts (THEME) use mid-tone colours that read on both grounds, on a
# transparent background with Streamlit's own chart theme for text and grid.
THEMES = {
    "light": {
        "bg": "#ffffff", "panel": "#e9eef4", "head": "#e9eef4",
        "text": "#20242c", "subtext": "#4a5262",
        "accent": "#2f5d8a", "accent_hover": "#244a6f", "on_accent": "#ffffff",
        "need": "#c2372f", "friend": "#b7791f", "empty": "#d3d9e1",
        "rule": "#20242c", "hair": "#c9d0da",
        "good": "#2e7d4f", "warn": "#a65f00", "bad": "#c2372f",
        "selection": "rgba(47,93,138,0.22)",
    },
    "dark": {
        "bg": "#16191f", "panel": "#1f232b", "head": "#262b35",
        "text": "#e9ecf1", "subtext": "#aab3c2",
        "accent": "#7fa8d6", "accent_hover": "#a0c0e3", "on_accent": "#16191f",
        "need": "#ef6b5e", "friend": "#e0b45c", "empty": "#3a414e",
        "rule": "#6b7587", "hair": "#343a45",
        "good": "#5fbf86", "warn": "#e0a24c", "bad": "#ef6b5e",
        "selection": "rgba(127,168,214,0.30)",
    },
}
INK = {k: f"light-dark({THEMES['light'][k]}, {THEMES['dark'][k]})" for k in THEMES["light"]}

# Chart colours: one value for both modes (≥3:1 against #ffffff and #16191f).
THEME = {
    "accent": "#4a7ab0", "need": "#d9534a", "friend": "#c08a2e",
    "empty": "rgba(128,138,155,0.40)", "card_border": "rgba(128,138,155,0.40)",
    "bg": "rgba(0,0,0,0)", "plot_bg": "rgba(0,0,0,0)", "plot_paper": "rgba(0,0,0,0)",
    "plot_font": None, "plot_font_size": 17, "plotly_tmpl": None,  # 1rem: no small print in charts either
    "grid_color": "rgba(128,138,155,0.22)", "axis_color": "rgba(128,138,155,0.70)",
    "zero_color": "rgba(128,138,155,0.70)",
}

# Chart text at 1rem (17px): Streamlit's chart theme sets ticks at 0.75 of that unless asked.
CHART_TEXT = dict(font_size=THEME["plot_font_size"], xaxis_tickfont_size=THEME["plot_font_size"],
                  yaxis_tickfont_size=THEME["plot_font_size"], legend_font_size=THEME["plot_font_size"])

st.markdown(theme_css(INK), unsafe_allow_html=True)

def _chart_axes(fig, xgrid=True, ygrid=True):
    """Apply consistent axis/grid styling that works in both light and dark mode."""
    fig.update_xaxes(
        showgrid=xgrid, gridcolor=THEME["grid_color"],
        linecolor=THEME["axis_color"], tickcolor=THEME["axis_color"],
        zerolinecolor=THEME["zero_color"],
    )
    fig.update_yaxes(
        showgrid=ygrid, gridcolor=THEME["grid_color"],
        linecolor=THEME["axis_color"], tickcolor=THEME["axis_color"],
        zerolinecolor=THEME["zero_color"],
    )
    return fig


# ── Shared challenge settings panel (T05, CHALLENGES.md §1) ─────────────────────
RANKS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ranks")
# Earliest date the challenge date pickers allow (BGG play logging goes back to ~2000)
CHALLENGE_MIN_DATE = dt.date(2000, 1, 1)


_SETTINGS_BOXES: dict = {}


def settings_box(prefix: str):
    """The Settings expander challenge_settings(prefix) drew this run, to draw more into."""
    return _SETTINGS_BOXES[prefix]


def settings_label(prefix: str, show: list, d: dict) -> str:
    """The Settings expander's label: "Settings" until the challenge is first loaded,
    then a summary of the main choices, e.g. "Settings · 2026 · Owned only · Normal",
    so the collapsed panel still says what is being counted."""
    ss = st.session_state
    if not ss.get(f"{prefix}_settings_loaded"):
        return "Settings"
    val = lambda name: ss.get(f"{prefix}_set_{name}", d.get(name))  # noqa: E731
    parts = []
    if "start" in show and "end" in show:
        a, b = val("start"), val("end")
        if isinstance(a, dt.date) and isinstance(b, dt.date):
            whole_year = a.year == b.year and (a.month, a.day, b.month, b.day) == (1, 1, 12, 31)
            parts.append(str(a.year) if whole_year else f"{a:%Y/%m/%d}–{b:%Y/%m/%d}")
    if "scope" in show and val("scope"):
        parts.append(str(val("scope")))
    if "difficulty" in show and val("difficulty"):
        parts.append(str(val("difficulty")))
    return " · ".join(["Settings"] + parts)


def challenge_settings(
    prefix: str,
    show: list,
    defaults: dict | None = None,
    labels: dict | None = None,
    levels: dict | None = None,
    scopes: list | None = None,
    games: pd.DataFrame | None = None,
    expanded: bool = True,
    typed_levels: list | None = None,
    extra=None,
    note: str | None = None,
) -> dict:
    """Draw the shared settings panel for one challenge and return its values.

    Only the settings named in ``show`` are drawn; the rest keep their default
    so callers can always read every key. Possible names:
    ``start``, ``end``, ``historical``, ``scope``, ``ranking``, ``difficulty``,
    ``exclusions``, ``play_count``.

    * ``defaults`` overrides the default value of any setting.
    * ``labels`` overrides a widget label (e.g. "Not played since (cutoff)").
    * ``levels`` maps difficulty name → target, e.g. {"Easy": 5, "Hard": 10};
      "Custom" is added automatically.
    * ``scopes`` limits the scope choices (default: all four).
    * ``games`` (objectid, name) is the list offered for exclusions.
    * ``typed_levels`` lists levels whose target the user types in (prefilled
      with the value from ``levels``), e.g. Diversity's Easy.
    * ``extra`` draws a challenge's own settings at the end of the panel and
      returns them as a dict, merged into the result.
    * ``note`` is the challenge's full rules, shown at the top of the panel
      ("How it's counted"); the title only carries the one-line rule.

    The panel stays open for more: ``with settings_box(prefix):`` draws a
    challenge's own settings into it, so every setting lives in Settings.

    Widget keys are ``{prefix}_set_<name>`` so every challenge stays independent.
    """
    today = dt.date.today()
    d = {
        "start":      dt.date(today.year, 1, 1),
        "end":        dt.date(today.year, 12, 31),
        "historical": False,
        "scope":      SCOPE_OWNED,
        "ranking":    RANKS_JAN1,
        "difficulty": None,
        "target":     None,
        "exclusions": [],
        "min_plays":  0,
        "max_plays":  None,
        "include_unplayed": True,
    }
    d.update(defaults or {})
    lab = {
        "start":      "Challenge start date",
        "end":        "Challenge end date",
        "historical": "Count historical plays (lifetime totals)",
        "scope":      "Game scope",
        "ranking":    "Ranks",
        "difficulty": "Difficulty",
        "exclusions": "Leave out these games",
        "min_plays":  "Min lifetime plays",
        "max_plays":  "Max lifetime plays (blank = no limit)",
        "include_unplayed": "Include unplayed games",
    }
    lab.update(labels or {})
    out = dict(d)
    k = lambda name: f"{prefix}_set_{name}"  # noqa: E731

    open_key = f"{prefix}_settings_open"
    box = _SETTINGS_BOXES[prefix] = st.expander(
        settings_label(prefix, show, d), expanded=st.session_state.get(open_key, expanded),
        key=open_key, on_change="rerun",
    )
    with box:
        if note:
            st.markdown(f"**How it's counted.** {note}")
        date_names = [n for n in ("start", "end") if n in show]
        if date_names:
            cols = st.columns(len(date_names))
            for col, name in zip(cols, date_names):
                with col:
                    # Streamlit's default range is only ±10 years around the value
                    out[name] = st.date_input(
                        lab[name], value=d[name], key=k(name),
                        min_value=CHALLENGE_MIN_DATE, max_value=dt.date(today.year + 5, 12, 31),
                        format="YYYY/MM/DD",
                    )

        if "historical" in show:
            out["historical"] = st.toggle(
                lab["historical"], value=bool(d["historical"]), key=k("historical"),
                help="Off: only plays from the start date count. On: lifetime plays count.",
            )

        row = [n for n in ("scope", "ranking") if n in show]
        if row:
            cols = st.columns(len(row))
            for col, name in zip(cols, row):
                with col:
                    if name == "scope":
                        options = scopes or SCOPES
                        idx = options.index(d["scope"]) if d["scope"] in options else 0
                        out["scope"] = st.selectbox(lab["scope"], options, index=idx, key=k("scope"))
                    else:
                        _opts = [RANKS_LIVE, RANKS_JAN1]
                        out["ranking"] = st.radio(
                            lab["ranking"], _opts, index=_opts.index(d["ranking"]), key=k("ranking"),
                            horizontal=True,
                            help="Jan 1 snapshot = BGG's ranks on Jan 1 of the start year (the "
                                 "challenges' rule), saved in data/ranks. Live = today's ranks.",
                        )

        if "difficulty" in show and levels:
            names = list(levels) + ["Custom"]
            default_level = d["difficulty"] if d["difficulty"] in names else names[0]
            c1, c2 = st.columns(2)
            with c1:
                out["difficulty"] = st.selectbox(
                    lab["difficulty"], names, index=names.index(default_level), key=k("difficulty")
                )
            with c2:
                if out["difficulty"] == "Custom":
                    first = next(iter(levels.values()))
                    out["target"] = st.number_input(
                        "Custom target", min_value=1, step=1,
                        value=int(d["target"] or first), key=k("target"),
                    )
                elif out["difficulty"] in (typed_levels or ()):
                    # a level whose number the user types (prefilled with the suggestion)
                    out["target"] = st.number_input(
                        f"{out['difficulty']} target", min_value=1, step=1,
                        value=int(levels[out["difficulty"]]), key=k(f"target_{out['difficulty']}"),
                    )
                else:
                    out["target"] = levels[out["difficulty"]]
                    st.markdown(f"Target: **{out['target']}**")

        if "exclusions" in show and games is not None and not games.empty:
            names_by_id = (
                games.drop_duplicates("objectid").set_index("objectid")["name"].to_dict()
            )
            options = sorted(names_by_id, key=lambda i: str(names_by_id[i]).lower())
            out["exclusions"] = st.multiselect(
                lab["exclusions"], options, default=[i for i in d["exclusions"] if i in names_by_id],
                format_func=lambda i: names_by_id.get(i, str(i)), key=k("exclusions"),
                placeholder="Pick games to skip (sold, lent out…)",
                help="DST (deferred, sold or traded), games you don't have to hand, pardoned games…",
            )

        if "play_count" in show:
            c1, c2, c3 = st.columns(3)
            with c1:
                out["min_plays"] = st.number_input(
                    lab["min_plays"], min_value=0, step=1, value=int(d["min_plays"] or 0),
                    key=k("min_plays"),
                )
            with c2:
                out["max_plays"] = st.number_input(
                    lab["max_plays"], min_value=0, step=1, value=d["max_plays"],
                    key=k("max_plays"), placeholder="no limit",
                    help="e.g. 4 for 'under 5', 9 for 'under 10'.",
                )
            with c3:
                st.markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
                out["include_unplayed"] = st.checkbox(
                    lab["include_unplayed"], value=bool(d["include_unplayed"]),
                    key=k("include_unplayed"), disabled=out["min_plays"] >= 1,
                    help="Games with 0 lifetime plays. Only when Min lifetime plays is 0.",
                )
            if out["min_plays"] >= 1:
                st.caption("Unplayed games are excluded because Min lifetime plays is 1 or more.")
            if out["max_plays"] is not None and out["max_plays"] < out["min_plays"]:
                st.caption("Max is below min, so no games will show.")

        if extra is not None:
            out.update(extra() or {})
    return out


# ── One challenge's error stays in its own tab ─────────────────────────────────
try:  # Streamlit's own control flow (st.rerun / st.stop) must pass through
    from streamlit.runtime.scriptrunner_utils.exceptions import RerunException, StopException
except ImportError:  # older Streamlit
    from streamlit.runtime.scriptrunner import RerunException, StopException


@contextlib.contextmanager
def tab_guard(name: str):
    """Run the picked challenge. An exception in it shows as an error in its place,
    with the details in an expander, instead of Streamlit's raw traceback."""
    try:
        yield
    except (RerunException, StopException):
        raise
    except Exception as e:  # noqa: BLE001 — shown to the user, the rest of the page goes on
        st.error(f"{name} hit an error and stopped: {type(e).__name__}: {e}. "
                 "Pick another challenge or tab: they still work.")
        with st.expander("Details"):
            st.exception(e)


DEFAULT_PREFIX = "_default_"


def follow_default(key: str, default, options=None) -> None:
    """Keep a keyed widget's value in step with a default that depends on other settings.

    Streamlit (1.4x+) identifies a widget with a ``key`` by that key alone, so a new
    ``value=`` / ``default=`` is ignored once the widget exists: Favorite Designer's
    picks stayed at the old level's count, Through the Years' last year at the old
    end date. Call this before drawing the widget **without** value/default: the
    value follows the default until the user changes it by hand. ``options`` (a
    multiselect's) drops picks that are no longer offered."""
    ss = st.session_state
    last = ss.get(DEFAULT_PREFIX + key, None)
    if key not in ss or (DEFAULT_PREFIX + key in ss and ss[key] == last and default != last):
        ss[key] = default
    if options is not None and isinstance(ss[key], list):
        keep = [v for v in ss[key] if v in set(options)]
        if keep != ss[key]:
            ss[key] = keep
    ss[DEFAULT_PREFIX + key] = default


LOADED_PREFIX = "loaded_"


def load_button(label: str, key: str) -> bool:
    """A challenge's Load button that only gates the first run.

    Once clicked, a ``loaded_<key>`` flag stays in session_state (not the result),
    so every later rerun recomputes the challenge from its current settings.
    Load everything clears the flags."""
    if st.button(label, key=key, on_click=_collapse_settings, args=(key,)):
        st.session_state[LOADED_PREFIX + key] = True
    return bool(st.session_state.get(LOADED_PREFIX + key))


def _collapse_settings(button_key: str) -> None:
    """Load's callback (runs before the rerun draws anything): fold the challenge's
    Settings away so its results come first, and switch the label to the summary."""
    cid = challenge_of_key(button_key)
    for p in (CHALLENGES[cid][3] if cid else ()):
        st.session_state[f"{p}settings_open"] = False
        st.session_state[f"{p}settings_loaded"] = True


# ── Challenge picker (a card per challenge, CHALLENGES.md §3) ──────────────────


def challenge_title(cid: str) -> str:
    """The challenge's card label, e.g. "📐 H-Index": its emoji, then its name. Cards are
    the one place emoji stay (DESIGN.md); the heading above a challenge is the name alone."""
    return f"{CHALLENGES[cid][0]} {CHALLENGES[cid][1]}"


def challenge_header(cid: str) -> None:
    """Part 1 of every challenge: its title and one-line rule. The full rules are in
    Settings (challenge_settings' ``note``); then come the Load button, the metric
    row, the results and the BGG post."""
    st.markdown(f"#### {CHALLENGES[cid][1]}")
    st.markdown(CHALLENGES[cid][2])


def challenge_picker() -> str:
    """Draw every challenge as a card (emoji, name, one-line rule); return the picked id.

    One radio group styled as a grid (theme_css): 4 cards a row on a desktop, 2 on a
    phone, nothing scrolls sideways, arrow keys move between cards. Only the picked
    challenge runs, so the other fifteen cost nothing."""
    ids = [c for group in CHALLENGE_KINDS.values() for c in group]  # listed by kind
    if st.session_state.get("ch_pick") not in ids:
        st.session_state["ch_pick"] = ids[0]
    return st.radio(
        "Challenge", ids, key="ch_pick", label_visibility="collapsed",
        format_func=challenge_title, captions=[CHALLENGES[c][2] for c in ids],
    )


GUILD_URL = "https://boardgamegeek.com/guild/3835"


def guild_footer() -> None:
    """The last line of the Challenges tab: where newcomers learn the challenges."""
    st.divider()
    st.markdown(f"New to these challenges? [Join the BGG Challenges Guild]({GUILD_URL})")


def keep_challenge_state(picked: str | None) -> None:
    """Hold the widget values of the challenges that aren't drawn this run.

    Streamlit drops a keyed widget's value when the widget isn't drawn, so without
    this, opening NxN and coming back would reset H-Index's settings. Writing each
    hidden value back to session_state keeps it (Streamlit's documented way).
    Download buttons can't be written; they hold no setting anyway."""
    ss = st.session_state
    hidden = tuple(p for cid, c in CHALLENGES.items() if cid != picked for p in c[3])
    if picked is None:
        hidden += PICKER_KEYS
    for k in list(ss.keys()):
        if isinstance(k, str) and k.startswith(hidden) and not k.endswith("_download"):
            ss[k] = ss[k]


# ── Shared challenge output helpers (CHALLENGES.md §6) ──────────────────────────
def post_box(text, file_name: str, key: str, settings=None) -> None:
    """The BGG post expander, the last part of every challenge: the post's own
    settings (``settings()`` draws them and returns their values), then a Copy post
    button (copy_button.py), the BBCode, and a secondary .txt download. ``text`` is the post, or a function
    that builds it from the settings' values."""
    with st.expander("BGG post"):
        cfg = settings() if settings else None
        if callable(text):
            text = text(cfg)
        if settings:
            st.divider()
        st.caption(
            "Geeklist / forum text (BBCode). Copy it, paste it on BGG, and come back "
            "to copy it again when you want to update your post."
        )
        copy_button(text, key=f"{key}_copy")
        st.code(text, language=None, wrap_lines=True)
        st.download_button(
            "Download .txt", text, file_name=file_name, mime="text/plain",
            key=f"{key}_download", on_click="ignore", type="secondary",
        )


@st.cache_data(show_spinner=False)
def load_rank_snapshot(date: str):
    """data/ranks/<date>.csv as ``objectid`` → rank, or None when the file isn't there."""
    path = os.path.join(RANKS_DIR, f"{date}.csv")
    return read_rank_snapshot(path) if os.path.exists(path) else None


def rank_snapshot_for(ranking: str, start):
    """The snapshot ranks for a challenge's Ranks setting (T27): None for live
    ranks, or when the Jan 1 file is missing (then a notice says live ranks are used)."""
    if ranking != RANKS_JAN1:
        return None
    date = snapshot_date(start)
    ranks = load_rank_snapshot(date)
    if ranks is None:
        st.info(f"No ranking snapshot for {date.replace('-', '/')} yet (data/ranks/{date}.csv): using live ranks. "
                "It's added on Jan 1 with scripts/fetch_rank_snapshot.py.")
    else:
        st.caption(f"Ranks as of {date.replace('-', '/')} ({len(ranks):,} ranked games); games unranked that day have no rank.")
    return ranks


def post_intro(key: str) -> str:
    """The BGG post's Intro: empty by default; when empty the post has no intro line."""
    return st.text_area(
        "Intro", key=f"{key}_post_intro", height=68,
        help="Your own words at the top of the BGG post, e.g. which level you're aiming for. "
             "Leave it empty for no intro.",
    )


def post_settings(key: str, missing: bool = False) -> dict:
    """The post settings of the Part 2 posts, drawn inside BGG post (pass it as
    ``post_box(..., settings=lambda: post_settings(key))``): Intro, names or [thing]
    links, and the done / to-do symbols (emoji codes like :star: or microbadge ids).
    ``missing`` adds the "Missing plays microbadge" id (empty = "N to go")."""
    intro = post_intro(key)
    c1, c2, c3 = st.columns(3)
    with c1:
        links = st.checkbox("Game names as BGG links", value=False, key=f"{key}_post_links",
                            help="Off: plain names. On: [thing=ID][/thing], which BGG shows as a link.")
    with c2:
        star = st.text_input("Done symbol", value=STAR, key=f"{key}_post_star",
                             help="An emoji code such as :star:, or a microbadge id such as 39148.")
    with c3:
        nostar = st.text_input("To-do symbol", value=NOSTAR, key=f"{key}_post_nostar")
    miss = ""
    if missing:
        miss = st.text_input("Missing plays microbadge", value="", key=f"{key}_post_missing",
                             help="A microbadge id such as 39147, shown before the plays still "
                                  "missing. Empty: just the number, e.g. \"3 to go\".")
    return {"intro": intro, "links": links, "star": star.strip() or STAR, "nostar": nostar.strip() or NOSTAR,
            "missing": miss.strip()}


LINK_COL = st.column_config.LinkColumn("BGG", display_text="Open", width="small")


def bgg_url(objectids: pd.Series) -> pd.Series:
    """BGG game page for each objectid."""
    return "https://boardgamegeek.com/boardgame/" + objectids.astype(int).astype(str)


_NEED_WORDS = ("to go", "need", "missing", "left", "still to play", "not started", "first gap")


def metric_cards(items: list, small: bool = False) -> None:
    """One boxed score strip from ``[(label, value), ...]`` or ``(label, value, colour)``.

    Values whose label says something is still needed ("Plays to go", "Bands left",
    "Years missing" …) are written in score red; a third tuple item overrides the
    colour. ``small`` sets the values at a smaller size for words (e.g. "Similar taste").
    """
    cells = []
    for item in items:
        label, val = item[0], item[1]
        colour = item[2] if len(item) > 2 else None
        cls = "value" + (" small" if small or len(str(val)) > 9 else "")
        if colour is None and any(w in str(label).lower() for w in _NEED_WORDS):
            cls += " need"
        # --len lets the CSS shrink a long number to fit its cell instead of wrapping it
        style = f' style="--len:{max(len(str(val)), 3)};{f"color:{colour}" if colour else ""}"'
        cells.append(f'<div class="cell"><div class="label">{label}</div>'
                     f'<div class="{cls}"{style}>{val}</div></div>')
    st.markdown(f'<div class="score-strip" style="--n:{len(items)}">{"".join(cells)}</div>',
                unsafe_allow_html=True)


def score_table(df: pd.DataFrame, cols: list, name_col: str, need_col: str | None = None) -> None:
    """A short "play next" list drawn as a ruled score-pad table.

    ``cols`` is ``[(header, column), ...]``. The ``name_col`` cell links to the game's
    BGG page (needs ``objectid``); ``need_col`` values are circled in red. Meant for
    short lists (a handful of rows); long or sortable lists stay st.dataframe.
    """
    from html import escape
    head = "".join(f'<th class="{"txt" if c == name_col else "num"}">{escape(h)}</th>' for h, c in cols)
    rows = []
    for _, r in df.iterrows():
        tds = []
        for _, c in cols:
            v = r[c]
            if c == name_col:
                url = f"https://boardgamegeek.com/boardgame/{int(r['objectid'])}"
                tds.append(f'<td class="txt"><a href="{url}" target="_blank" rel="noopener">{escape(str(v))}</a></td>')
            elif c == need_col:
                tds.append(f'<td class="num"><span class="ring">{v}</span></td>')
            else:
                tds.append(f'<td class="num">{escape(str(v))}</td>')
        rows.append("<tr>" + "".join(tds) + "</tr>")
    st.markdown(f'<table class="score-table"><thead><tr>{head}</tr></thead>'
                f'<tbody>{"".join(rows)}</tbody></table>', unsafe_allow_html=True)


def done_line(text: str) -> None:
    """A finished goal, said in one line of tally green under the score strip: the strip
    already shows the numbers, so this is a sentence, not another box. ``**bold**`` works."""
    from html import escape
    html = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(text))
    st.markdown(f'<p class="done-line">{html}</p>', unsafe_allow_html=True)


def fd_level_summary(level, counts, custom_count, custom_mode, obsessed_all, historical):
    """Five and Dime level card (T12): games at 5 / 10 against the chosen level."""
    n5, n10, all_played = counts
    g = five_and_dime_goal(level, n5, n10, custom_count, custom_mode,
                           all_played if obsessed_all else None)
    how = "reached in the period" if historical else "with that many plays in the period"
    if level == FD_OBSESSED and obsessed_all:
        tiles = [("Played games at 5+", f"{all_played[0]}/{all_played[1]}")]
    else:
        tiles = [("Games at 5", n5)] + ([] if level == FD_OBSESSED else [("Games at 10", n10)])
    metric_cards([(f"{level}", "Done" if g["done"] else "In progress")] + tiles)
    if g["done"]:
        done_line(f"**{level}** complete: {g['goal']} ({how}).")
    else:
        left = []
        if g["need_5"]:
            left.append(f"{g['need_5']} more game(s) to 5")
        if g["need_10"] and not (level == FD_OBSESSED):
            left.append(f"{g['need_10']} more game(s) to 10")
        joiner = " and " if (level in ("Normal", "Extreme") or (level == FD_CUSTOM and custom_mode == "and")) else " or "
        st.info(f"**{level}** goal: {g['goal']} ({how}). Still needed: {joiner.join(left)}.")


def square_rows(rows: list, size: int = 18) -> None:
    """Rows of small squares: ``[(label, filled, total), ...]``.

    Filled squares use the accent colour, the rest the card border colour.
    Used by the NxN grid and the Staircase triangle.
    """
    def sq(on):
        bg = INK["accent"] if on else INK["empty"]
        return (f'<span style="display:inline-block;width:{size}px;height:{size}px;'
                f'margin:1px;border-radius:3px;background:{bg}"></span>')
    html = []
    for label, filled, total in rows:
        cells = "".join(sq(i < filled) for i in range(int(total)))
        html.append(
            f'<div style="display:flex;align-items:center;gap:0.6rem;line-height:1">'
            f'<div style="white-space:nowrap">{cells}</div>'
            f'<div style="color:{INK["text"]}">{label}</div></div>'
        )
    st.markdown("".join(html), unsafe_allow_html=True)


# ── Game scope with played games outside the collection (T20) ──────────────────
def details_with_progress(ids, what: str = "games") -> pd.DataFrame:
    """``fetch_game_details(ids)`` with a "Game details i/n" progress bar
    drawn here, outside the cache (thing_store). Games Load everything
    already read (``thing_details``) are taken from there, without a request."""
    ids = tuple(sorted({int(i) for i in ids}))
    # Load everything already read /thing for every owned and played game
    known = st.session_state.get("thing_details")
    have = known[known["objectid"].isin(ids)] if known is not None and not known.empty else None
    if have is not None:
        missing = tuple(i for i in ids if i not in set(have["objectid"]))
        if not missing:
            return have.reset_index(drop=True)
        ids = missing
    bar = st.empty()

    def show(i, n):
        bar.progress(i / n, text=f"Game details {i}/{n} ({what})…")
    try:
        fetched = fetch_game_details(ids, progress=show)
    finally:
        bar.empty()
    return fetched if have is None else pd.concat([have, fetched], ignore_index=True)


def ensure_played_extra() -> pd.DataFrame:
    """Details (/thing: year, rank, categories, designers…) for played games that
    aren't in the collection (T20), kept in ``played_extra``.

    Load everything fills it; this only fetches (with a progress bar) when that
    failed or the session predates it."""
    if "played_extra" in st.session_state:
        return st.session_state["played_extra"]
    ids = st.session_state.get("played_extra_ids", ())
    plays = st.session_state.get("all_plays")
    if not ids or plays is None:
        return pd.DataFrame()
    try:
        details = details_with_progress(ids, "played games not in your collection")
    except BGGError as e:
        st.warning(f"Details for played games outside your collection didn't load: {e}")
        details = pd.DataFrame()
    st.session_state["played_extra"] = played_extra_games(ids, details, plays)
    return st.session_state["played_extra"]


def scope_extra(need_details: bool = False) -> pd.DataFrame:
    """Rows for played games that aren't base games in the collection: owned
    expansions and ``played_extra``. ``need_details`` fetches ``played_extra``
    if it isn't loaded yet; otherwise it's used only when already there."""
    if need_details:
        ensure_played_extra()
    parts = [st.session_state.get(k) for k in ("expansions", "played_extra")]
    parts = [p for p in parts if p is not None and not p.empty]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def scope_links(scope_games: pd.DataFrame, col: str, what: str = "games in scope") -> dict:
    """``objectid`` → families / categories / mechanics / designers (``col``) for the
    games in scope (T21). Collection games are fetched from /thing (cached 24 h,
    with a progress bar); played games outside the collection use ``played_extra``."""
    extra = st.session_state.get("played_extra")
    known = set(extra["objectid"].astype(int)) if extra is not None and not extra.empty else set()
    ids = [int(i) for i in scope_games["objectid"] if int(i) not in known] if not scope_games.empty else []
    details = details_with_progress(ids, what) if ids else pd.DataFrame()
    return game_links(details, extra, col=col)


def games_in_scope(coll, plays, scope, extra=None, need_details: bool = False):
    """``bgg_logic.games_in_scope`` with ``scope_extra()``, so *All played games*
    knows the year and rank of games you played but don't have in the collection.

    Pass ``need_details=True`` from a tab that uses year, rank, categories… of
    those games (only fetched for *All played games*); other tabs get them only if
    they were already loaded."""
    if extra is None:
        extra = scope_extra(need_details and scope == SCOPE_PLAYED)
    return _games_in_scope(coll, plays, scope, extra=extra)


# ── BGG API helpers ─────────────────────────────────────────────────────────────
BGG_API = "https://boardgamegeek.com/xmlapi2"
# BGG answers are cached for an hour, so loading the same user again is fast.
# The sidebar's "Refresh from BGG" checkbox clears the caches first.
BGG_CACHE_TTL = 3600
# Game details (/thing) change rarely: kept for a day per game (bgg_api.THING_TTL).


def thing_batches(ids) -> int:
    """Number of /thing requests for ``ids`` (THING_BATCH ids each)."""
    return max(1, (len(ids) + THING_BATCH - 1) // THING_BATCH)

def get_token() -> str:
    """BGG API token: session (if ever set), then .streamlit/secrets.toml, then the
    BGG_TOKEN environment variable. Returns "" when none is set."""
    token = st.session_state.get("api_token", "")
    if not token:
        try:
            token = st.secrets.get("BGG_TOKEN", "")
        except Exception:  # no secrets.toml at all
            token = ""
    return (token or os.environ.get("BGG_TOKEN", "")).strip()


def get_headers():
    token = get_token()
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}

def _get_xml(url: str, params: dict) -> ET.Element | None:
    """BGG GET with a timeout and capped retries (see bgg_api.get_xml).

    Returns None for 400/404, raises BGGAuthError on 401/403 and BGGError
    once retries run out, so the app shows an error instead of spinning.
    """
    return bgg_get_xml(url, params, token=get_token())

@st.cache_data(ttl=24 * 3600, show_spinner=False)
def check_user(username: str) -> bool | None:
    """True when BGG knows ``username``, False when it doesn't, None when BGG
    couldn't be asked (then loading goes on and the collection decides)."""
    try:
        root = _get_xml(f"{BGG_API}/user", {"name": username})
    except BGGAuthError:
        raise
    except BGGError:
        return None
    if root is None:  # no answer to go by: don't block the load on it
        return None
    return parse_user(root) is not None


@st.cache_data(ttl=BGG_CACHE_TTL, show_spinner=False)
def fetch_collection(username: str, expansions: bool = False) -> pd.DataFrame:
    """Fetch a user's BGG collection including status, last-modified date, and original name.

    By default returns base games only (``excludesubtype=boardgameexpansion``).
    With ``expansions=True`` it returns only the expansions
    (``subtype=boardgameexpansion``); the app keeps those in their own
    DataFrame. Every row has an ``is_expansion`` flag.

    Acquisition date and price are private on BGG (only visible to the logged-in
    owner), so they are not read here. `acquiredfrom` is the seller/source, not a date.
    """
    params = {"username": username, "stats": 1}
    if expansions:
        params["subtype"] = "boardgameexpansion"
    else:
        params["excludesubtype"] = "boardgameexpansion"
    root = _get_xml(f"{BGG_API}/collection", params)
    if root is None:
        return pd.DataFrame(columns=[
            "objectid", "name", "year", "rating", "numplays",
            "status", "thumbnail", "last_modified", "is_expansion",
        ])

    rows = []
    for item in root.findall("item"):
        status_el = item.find("status")
        own        = status_el.attrib.get("own", "0") == "1"        if status_el is not None else False
        prev_owned = status_el.attrib.get("prevowned", "0") == "1"  if status_el is not None else False
        last_mod   = status_el.attrib.get("lastmodified", "")       if status_el is not None else ""

        # Prefer original_name (sortindex=1 is the primary/original name)
        # BGG returns <name sortindex="1"> for the primary name
        name_el = item.find("name")
        name = name_el.text.strip() if name_el is not None and name_el.text else ""

        # Year published (from collection item, not game details)
        year_el = item.find("yearpublished")
        year = year_el.text.strip() if year_el is not None and year_el.text else ""

        # Thumbnail
        thumb_el = item.find("thumbnail")
        thumbnail = thumb_el.text.strip() if thumb_el is not None and thumb_el.text else ""

        # User rating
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

        # Plays
        numplays_el = item.find("numplays")
        try:
            numplays = int(numplays_el.text) if numplays_el is not None and numplays_el.text else 0
        except (ValueError, TypeError):
            numplays = 0

        # BGG rank (overall boardgame rank from stats)
        rank = None
        for rank_el in item.findall(".//rank"):
            if rank_el.attrib.get("name") == "boardgame":
                v = rank_el.attrib.get("value", "")
                try:
                    rank = int(v)
                except (ValueError, TypeError):
                    rank = None
                break

        # Determine status label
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
            "is_expansion":  expansions,
        })

    if not rows:
        return pd.DataFrame(columns=[
            "objectid", "name", "year", "rating", "numplays",
            "status", "thumbnail", "last_modified", "own", "is_expansion",
        ])

    df = pd.DataFrame(rows)
    df = df[(df["own"]) | (df["status"] == "Prev. owned") | (df["rating"].notna()) | (df["numplays"] > 0)]

    # Parse last_modified as datetime for sorting
    df["last_modified_dt"] = pd.to_datetime(df["last_modified"], errors="coerce")
    # Convert year to int so numeric sort works (empty strings become NaN)
    df["year_int"] = pd.to_numeric(df["year"], errors="coerce")
    return df.sort_values("name").reset_index(drop=True)


# Cached functions must not call Streamlit elements (st.progress, st.warning, …):
# on a cache hit Streamlit replays those calls into containers that may no longer
# exist (CacheReplayClosureError). They return data only; the uncached wrappers
# below loop over the batches / pages, draw the progress bars and show warnings.
_NETWORK_CALLS = {"thing": 0, "plays": 0}  # bumped on every real BGG request


@st.cache_resource(show_spinner=False)
def thing_store() -> ThingStore:
    """/thing details per game id, shared by every user and session of this
    server process; each game expires 24 h after it was fetched (THING_TTL)."""
    return ThingStore()


def _fetch_thing_batch(batch: tuple) -> tuple[list, bool, str]:
    """One /thing?stats=1 request for up to THING_BATCH ids. Returns
    ``(parsed items, ok, error)``; ok is False when BGG sent nothing, and
    ``error`` says why when the request failed (too slow, rate limited…)."""
    _NETWORK_CALLS["thing"] += 1
    try:
        root = _get_xml(f"{BGG_API}/thing", {"id": ",".join(map(str, batch)), "stats": 1})
    except BGGAuthError:
        raise
    except BGGError as e:
        return [], False, str(e)
    return parse_thing_details(root), root is not None, ""


def fetch_game_details(game_ids, progress=None) -> pd.DataFrame:
    """/thing details for ``game_ids`` (see ``details_frame``).

    One row per (game, mechanic), as the Mechanics and Compatibility tabs expect,
    plus per-game columns: type, year_int, rank, and categories / families /
    designers / mechanics as tuples (T21). Games are kept per id in
    ``thing_store()`` (shared across users, 24 h); only ids that are missing or
    expired are requested, 20 per request, 1.5 s apart.
    ``progress(done, total)`` is called after each request.
    """
    ids = sorted({int(g) for g in game_ids if int(g) > 0})
    store = thing_store()
    fresh, missing = store.lookup(ids)
    batches = [tuple(missing[i:i + THING_BATCH]) for i in range(0, len(missing), THING_BATCH)]
    failed, errors = 0, []
    for k, batch in enumerate(batches, 1):
        if k > 1:
            time.sleep(1.5)  # be kind to the API
        items, ok, error = _fetch_thing_batch(batch)
        if ok:
            store.put(batch, items)
        failed += not ok
        if error:
            errors.append(error)
        fresh.update({int(it["objectid"]): it for it in items})
        if progress:
            progress(k, len(batches))
    things = [fresh[i] for i in ids if fresh.get(i) is not None]
    if errors:
        st.error(
            f"{len(errors)} of {len(batches)} game-detail request(s) to BGG failed, so some games "
            f"have no year, rank, designers… for now. {errors[-1]} Loading again later only asks "
            "for the missing games."
        )
    elif batches and failed == len(batches):
        st.warning(
            f"BGG returned no data for all {len(batches)} request(s). "
            "This usually means rate limiting — wait 30 seconds and try again."
        )
    return details_frame(things)


@st.cache_data(ttl=BGG_CACHE_TTL, show_spinner=False)
def fetch_expansion_bases(expansion_ids: tuple) -> pd.DataFrame:
    """Base game(s) of each expansion (T19): ``expansion_id``, ``base_id``, ``base_name``.

    Reads each expansion's ``/thing`` ``link[@type="boardgameexpansion"][@inbound="true"]``,
    then checks the linked ids with a second ``/thing`` call and keeps only those
    that are base games (an expansion can also point at another expansion).
    """
    def things(ids):
        items = []
        ids = [int(i) for i in ids if int(i) > 0]
        for i in range(0, len(ids), 20):  # BGG allows up to 20 ids per /thing request
            if i > 0:
                time.sleep(1.0)
            items += parse_thing_links(_get_xml(f"{BGG_API}/thing", {"id": ",".join(map(str, ids[i:i + 20]))}))
        return items

    exp_items = things(expansion_ids)
    targets = sorted({lnk["id"] for it in exp_items for lnk in it["links"] if lnk["inbound"]})
    known = {it["id"]: it["type"] for it in exp_items}
    unknown = [t for t in targets if t not in known]
    if unknown:
        time.sleep(1.0)
        known.update({it["id"]: it["type"] for it in things(unknown)})
    base_ids = [t for t in targets if known.get(t) == "boardgame"]
    return expansion_base_links(exp_items, base_ids=base_ids)


@st.cache_data(ttl=BGG_CACHE_TTL, show_spinner=False)
def _fetch_plays_page(username: str, page: int, start_date: str = "", end_date: str = "") -> tuple[list, int]:
    """One /plays page (100 plays), cached for an hour. Returns ``(rows, total)``:
    one row per play (quantity expanded) and BGG's total play count."""
    _NETWORK_CALLS["plays"] += 1
    params = {"username": username, "subtype": "boardgame", "page": page}
    if start_date:
        params["mindate"] = start_date
    if end_date:
        params["maxdate"] = end_date
    root = _get_xml(f"{BGG_API}/plays", params)
    if root is None:
        return [], 0
    rows = []
    for play in root.findall("play"):
        date_str = play.attrib.get("date", "")
        try:
            quantity = int(play.attrib.get("quantity", 1))
        except (ValueError, TypeError):
            quantity = 1
        item_el = play.find("item")
        if item_el is None:
            continue
        objectid = int(item_el.attrib.get("objectid", 0))
        game_name = item_el.attrib.get("name", "")
        incomplete = play.attrib.get("incomplete", "0") == "1"
        # An expansion play is tagged with both boardgame and boardgameexpansion
        subtypes = {s.attrib.get("value", "") for s in item_el.findall("subtypes/subtype")}
        is_expansion = "boardgameexpansion" in subtypes
        rows += [{"date": date_str, "objectid": objectid, "game_name": game_name,
                  "incomplete": incomplete, "is_expansion": is_expansion}] * max(1, quantity)
    return rows, int(root.attrib.get("total", 0))


def fetch_plays(username: str, start_date: str = "", end_date: str = "", progress=None) -> pd.DataFrame:
    """All logged plays for a user between start_date and end_date (YYYY-MM-DD).

    Pages are fetched (and cached) one by one; ``progress(page, pages)`` is called
    after each. Returns one row per play (quantity is expanded) with columns:
    date, objectid, game_name, incomplete (True when BGG's play@incomplete is set),
    is_expansion (True when the played item is an expansion; /plays?subtype=boardgame
    returns those too)."""
    all_rows, page = [], 1
    while True:
        before = _NETWORK_CALLS["plays"]
        rows, total = _fetch_plays_page(username, page, start_date, end_date)
        went_to_bgg = _NETWORK_CALLS["plays"] != before
        if not rows:
            break
        all_rows += rows
        pages = max(1, (total + 99) // 100)
        if progress:
            progress(page, pages)
        if page >= pages:
            break
        page += 1
        if went_to_bgg:
            time.sleep(1.0)  # be kind to the API between pages

    if not all_rows:
        return pd.DataFrame(columns=["date", "objectid", "game_name", "incomplete", "is_expansion"])
    df = pd.DataFrame(all_rows)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df.dropna(subset=["date"]).reset_index(drop=True)


# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## BGG Tools")
    username = st.text_input("Your BGG username", placeholder="e.g. your BGG login name", key="sb_username")

    load_btn = st.button("Load everything", width="stretch")
    refresh_bgg = st.checkbox(
        "Refresh from BGG", value=False, key="sb_refresh",
        help="BGG data is kept for an hour (game details for a day). Tick this to fetch everything again "
             "(e.g. right after logging new plays).",
    )
    # The Tiers tab's own "Refresh from BGG" button: load everything again, fresh
    if st.session_state.pop("tl_refresh_request", False):
        username = username or st.session_state.get("username", "")
        load_btn = refresh_bgg = True
    if load_btn and not get_token():
        st.error(
            "No BGG API token found. Add `BGG_TOKEN = \"...\"` to `.streamlit/secrets.toml` "
            "(or set the BGG_TOKEN environment variable) and reload the page. "
            "Get a token at [boardgamegeek.com/applications](https://boardgamegeek.com/applications)."
        )
    elif load_btn and username:
        username = username.strip()
        _load_t0 = time.monotonic()
        for key in ["collection", "expansions", "all_plays", "plays_error", "game_details",
                    "played_extra", "played_extra_ids", "thing_details", "load_seconds",
                    "ex_unused_bases"]:
            st.session_state.pop(key, None)
        for key in [k for k in st.session_state if str(k).startswith(LOADED_PREFIX)]:
            st.session_state.pop(key, None)

        progress = st.sidebar.progress(0, text="Checking the username…")

        # Cached for an hour (BGG_CACHE_TTL); only fetch again when asked to
        if refresh_bgg:
            fetch_collection.clear()
            thing_store().clear()
            _fetch_plays_page.clear()
            fetch_expansion_bases.clear()

        # Step 0 — is there such a user? (BGG answers an unknown name with an empty collection)
        try:
            _user_known = check_user(username)
        except BGGError as e:
            st.error(f"Couldn't check the username: {e}")
            _user_known = None
        # Step 1 — collection (base games only; every tab uses this)
        df_raw = pd.DataFrame()
        if _user_known is False:
            st.error(f"BGG has no user named **{username}**. Check the spelling: it's your BGG login name, "
                     "not your real name.")
        else:
            progress.progress(3, text="Fetching collection…")
            try:
                df_raw = fetch_collection(username)
            except BGGError as e:
                st.error(f"Couldn't load the collection: {e}")
        progress.progress(10, text="Fetching expansions…")

        # Step 1b — expansions, kept apart; only the Collection tab can show them (T10)
        df_exp = pd.DataFrame()
        if not df_raw.empty:
            try:
                df_exp = fetch_collection(username, expansions=True)
            except BGGError as e:
                st.error(f"Expansions didn't load: {e}")
        st.session_state["expansions"] = df_exp
        progress.progress(15, text="Fetching play history…")

        if not df_raw.empty:
            # Step 2 — play history (game details are fetched on demand, see below)
            def _plays_progress(page, pages):
                progress.progress(15 + int(50 * page / pages), text=f"Plays page {page}/{pages}…")
            try:
                st.session_state["all_plays"] = fetch_plays(username, progress=_plays_progress)
            except Exception as e:
                # Leave all_plays unset so the Challenges tab says it failed, not "no plays"
                st.error(f"Play history didn't load: {e} Challenges won't work until it loads.")
                st.session_state["plays_error"] = str(e)

            # Step 3 — ids of played games that aren't in the collection (T20)
            _extra_ids = unowned_played_ids(st.session_state.get("all_plays"), df_raw, df_exp)
            st.session_state["played_extra_ids"] = _extra_ids

            # Step 4 — /thing details (year, rank, designers, families…) of the collection's
            # base games and played games outside it, 20 ids per request. The tabs that
            # need them (Designers, Families / Categories / Mechanics, Centuries, Through
            # the Years, Old but Good, Mechanics Explorer) then open without fetching.
            # The year comes from here: the collection's <yearpublished> is the year of the
            # version the user picked (Ra: 1999, not a 2015 edition). Of the expansions in
            # the collection (they can be hundreds) only those with logged plays are read:
            # they're the ones "All played games" puts in scope. The others keep the
            # collection's year, and the Expansions tab does its own /thing lookup.
            _played = (set(st.session_state["all_plays"]["objectid"].astype(int))
                       if st.session_state.get("all_plays") is not None else set())
            _exp_played = ([int(i) for i in df_exp["objectid"] if int(i) in _played]
                           if not df_exp.empty else [])
            _all_ids = [int(i) for i in df_raw["objectid"]] + list(_extra_ids) + _exp_played

            def _details_progress(i, n):
                progress.progress(65 + int(35 * i / n), text=f"Game details {i}/{n}…")
            try:
                _things = fetch_game_details(_all_ids, progress=_details_progress)
            except BGGError as e:
                st.warning(f"Game details didn't load ({e}); years are the collection's.")
                _things = pd.DataFrame()
            st.session_state["thing_details"] = _things
            df_raw = apply_thing_years(df_raw, _things)
            if _exp_played:
                st.session_state["expansions"] = apply_thing_years(df_exp, _things)
            if not _things.empty:
                st.session_state["game_details"] = _things[_things["objectid"].isin(set(df_raw["objectid"]))]
                if st.session_state.get("all_plays") is not None:
                    st.session_state["played_extra"] = played_extra_games(
                        _extra_ids, _things, st.session_state["all_plays"]
                    )

        st.session_state["collection"] = df_raw
        st.session_state["username"]   = username
        st.session_state["user_known"] = _user_known
        st.session_state["load_seconds"] = time.monotonic() - _load_t0
        progress.progress(100, text="Done!")
        progress.empty()

    # One status note: what was loaded, then the fine print.
    _status, _fine = [], []
    if "collection" in st.session_state and not st.session_state["collection"].empty:
        df_s = st.session_state["collection"]
        owned = (df_s["status"] == "Owned").sum()
        _status.append(f"<b>{len(df_s):,}</b> items ({owned:,} owned)")
        n_exp = len(st.session_state.get("expansions", pd.DataFrame()))
        if n_exp:
            _fine.append(f"+ {n_exp} expansions (shown in the Collection tab)")
    if "all_plays" in st.session_state:
        np_ = len(st.session_state["all_plays"])
        _status.append(f"<b>{np_:,}</b> plays" if np_ else "No plays logged on BGG for this user.")
    _n_extra = len(st.session_state.get("played_extra_ids", ()))
    if _n_extra:
        _state = ("details loaded" if "played_extra" in st.session_state
                  else "details load when needed")
        _fine.append(f"+ {_n_extra} played games not in your collection — {_state}")
    if "load_seconds" in st.session_state:
        _fine.append(f"Loaded in {st.session_state['load_seconds']:.1f} s")
    if _status or _fine:
        st.markdown(
            '<div class="note-box status-note">'
            + "".join(f'<div class="line">{s}</div>' for s in _status)
            + "".join(f'<div class="fine">{s}</div>' for s in _fine)
            + "</div>",
            unsafe_allow_html=True,
        )

    # ── Powered by BGG (required by XML API Terms of Use) ──
    st.markdown('<div class="sidebar-gap"></div>', unsafe_allow_html=True)
    st.markdown(
        '''<a href="https://boardgamegeek.com" target="_blank" rel="noopener">
        <img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAXAAAABsCAYAAABzeulrAAAACXBIWXMAAC4jAAAuIwF4pT92AAAPLElEQVR4nO2du49bxxWHZzfbucimcWuqNyC5CsCC2k2dwFTldJTcG5ZTpQksIU2qyIL/AC27pBKNpI4oFQJcmQHcm27dWCnSMdpgqKF0dXfOPO6cuXzo+wBBwC73cu48fnPmzDkzBgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAKpx9K5V7WpsTo0xY2PMzZOZubMDRQIA6MTJu1Jtq7E5M8ZMnHhbEb+/A8UCAOjMQQv4amwGxpjPnWgPGr96YYz5aotFAwAo5uAEvOEiscJ9Q/jY7GS2FnEAgL3lYAR8NV6L9sZFEgP3CQDsPXst4Kvx2sK2on3b+bVTuDiZmeV2Sw4AUM7eCbjza29cJIOEP2kzrVtCAIB+2AsBb/i1P050kUjMT2ZmXre0AAD9sNMC7gn9K+Xhdt8IAECPnUvkCYT+lbI8mZlr23krAAB9dsICTwz9K4XIEwA4KLZqgWeG/pWA9Q0AB0fvFnjH0L9SiDwBgIOjFwFXCP0rgbR5ADhIqgm4YuhfKRfNtHkX2XLmynWLpB4A2FfUfeAVQv9KOXcbozedcL8u08ns3TtOFwAOBxULvGLoX5CjazeMeX9gLr+dhT72RPg5ljcA7DVFAu6iSL6sGPonYsX7+I+Pzf/+8FHXRyDgALDXHBcW/uNtiLd579Qc//mJuXwyNea/nU+FRcABYK8pFfAfe395J972/5f/uih5Uv9lBwBQpFTA+7VinXhb98mlFe+fir4eCxwA9pr9EfCGeFte/r04Mx4BB4C9Zj8EvCXel9/PS61vg4ADwL5TJOC9JMG0xNtyWW5991N2AICKlFrgpqol6xPv7+evLPAyuNAYAPaenRbw408fvCXelnXoYDmLWmUGAOgLjUzMKgJ+/Nkjc/Sb22//8Kflq+iTctQt8NFwcs8lNXXF1uOtZ8+nVyaX0XBiE6YeFGS5zt2z33rv0XByKXz+/Nnz6bz12Z89RyN89ez59IvW52w573qeab9/1vhcaX3df/Z8eq/9Q6GcOSxcWb39ejSc/FCSbfzs+fTK8Q2j4eQskDEcw7bTF75+sw+MhhM7yB8VFvVKP/TU76PCLHFvfzNv3uFBYb8Tnx9CwwJXj6f2irdO5MmGf2s9SJGBT9BGw4n9+ePCznfmju/thJtAfJ3Tl8R15vuOpngrIfnRSs/fueEGo0RJO0iGQ0kynK3v75xI7SMaR2/cdSJ6BaXxI9KYHEr7XSe/8M65UCTxthmXkTNPcqjhA7+p8AzfqY2dhbfF9YK//TjlQ6Ph5FQQI1/DadRX+/u1Bql3MLr3K0GykjUOfSu1YrfFL5W+V2p7rXsHpLabKDy7Mzsl4KJ4W9/3Px+WpM232dXlpm8W/kDp2b6VUuqsLx0H3BZr6XPfJH5PDr42rH2QWq1jI0om1w0DxQmsT2ofxaE1QUjio1XnnTRpZ3zgIfG2vPyH6p0MNSzwWh1xq4My4D4xnp9LVrVvoiha8rf9+UJ5ulJrY/6p8HOtcg9Syp7qbvHsg5xJvw/9riek99Yal9LzVdpO6M9RigXcxlOvCq9rWEebBMR7vXGpZ33bMtewwKWGvPBc6SZtWPkGuPRc+w7tjZuzwMZg1wEVdJ9Yt0Kj8/mEYSFtCArcLyhraLCee34mtYO0rxMSPt/z20j1IE3S7b4ziGyWpdZz0obpaDiZPXs+vRX4u6PE34WQ6lTapJY23nMnXd/4EQn0YanPWbfhw8wyZaN1I8+yq6Vohfvod76ghTcobl6aShEooXefeiyZnMdLHeQb4bk5kR2LBEs49ntbvrmrA189XIn7HA0nIaGdV7DeFr5nBtoht48sC8ss9Z8fPW3s3ew2YZFp/n2OxfjaNPP83TLldwXkGllSm0n998r4ySVSlw/7WIVo+MBN1waz4m1dJyGU0uab1LC+kyevSKPnlM1XKbnP/o/w2bXAOqFNfTdpHebrxKFylkywkgvnyjMjk67UDpKvunMHrdwffLQnzxeujeae72u2Xfvvlom/E4lM5L42Ez/fIYxSQwf6P0q7xfYE/P1BVLwtRx+eXUnmKaSG/ztnECZ32oiv0lfnoQ6e896b90lZKmyE0CeeS2FgieJZKZ7ZV1ddVoylrgsfWSIW2NTuWgbrJrFx/9YFdCvwuRwrO7WvhcZNjoHi/b7cCUKZXgIltFwo+bHgNinn25k5+nXcgX702SNz2f3mnTY1YsC1hDNnEOY8V+pMse9L2d3YCKFvspHiPkXxHA0nMf/slYSkBtKE5+ufongElr5Suc8i5V6EEk0C5Ew8qf2hXUfNumk/u9lv2n28+XftZ6aOsdAk6ouqkQwKqZ8lTxCj4eRx4PPWDerLIBQNrGYfdausx4GydE7E0vSBZ/Py6zvmFx+erc88CbG+Pu3398zLv2UnKvno8xwUX72EGr39+dwlY7ILIVC+NTnuE/dZXyNKUReh0K6gz73jbr3vb7os66T6kPz/G0LjI6c/mIDIdDVMbrqsWONxEYWeqTGOQnWWmpn6wm18+wiNn6YP/3bEWMk9v6Pdbncj/bpzJMtWBdxGllgRt3dbxjj65Etz9O3MXP5QvDKpsbSRhLPUos5aMgbo0j4+a2fhGRTipBHIvuzqExPfO7Jcvt4QqQ1SdI23fxQm8XTJVq6RtWk8In0miMtFy+pst3OzTtt1mbp5V5rjsDlGIDfEr123sY1/6fnRPRHXbz6PPL+zJmkJeGesG2VLrpQ+GBQKh9TBpQbPcSGYyETQbpClC4vybVz4RLzGDnyoo4cENiebtYZwhupZEoHcQZ1a36kTkbR62qCRIVx6LMHTiHESHT/O+o6VQ2q/lAnibqzOu8aAG41NzNV43bHjJnQAa4WnxHlvXCmFPFiN1RInNkiDexPy1fyXIwRaSTzeyg343a57vnsa2FjyTRyh7Msa53bUzogrPSBLInmVpXTeSbue7jf+Ndv3UUFmZ+rkU1Kn9m+/jGhPSvmjYbeBcSI9f+16SrS+i0LsiixwJ95PirOR+nWl2DJ/txqbW4oJPRoTgs/ikTrIlc9GXAi57+lbDtkl9dITOx1KZMjlIuJuCFmZWgIu+X1D9RtLVAgN0qAIZJDaxm99XzNZZjSc3AyUJyVnwLgEnFSLUqpTX/KbtBFoN5BvCCIrjcv1+HETVPN7fGIeepfYhvKgkczzgbBq2Y6Aq4m3o2dXiq3YJ6uxOS8V8Yhw5uDrKDmipL2qaDJr+BlTkrYW0iCO1NeVpKcMNM68mAnRBiEWXY4BbZDTxklRDxIeP34wxLXpW3ZRNOtIGs+RwXc61FsIb5JNIPFK6vvBsene754JJ0h12RNZmDeW+8K8WT35BLxoM7iTgGuL94aeo1JOnYh/VHi9mkYdLJ3V8ZoOCR6h2OqQKM4TLKumlZIi4KFd+9zY31SkwbpslGcilH0eCBXbkBvhEyXiosiZyLom8Qxa4Y/Ntgm9V6fEnSYRd1At99EGjYPQcg03rZXWW3S1wAdVLL7tRKWUhkOVDsKl20lvlyM3CaHWoVfLVjTJ0wTB7+TqyDwzJZX5xkIeDSfSMtYUWJAlZc5ts9Jop/aYlfYvTKbbTTs0N2tQC9Z61gQRc7eUlkchft9LJwE/mZnZatz9/JMQa1fK9/N1BmYM624pFPCLk1k9AXfZbTW44VlOZoXFZdC2pmNiIWVfbggl8aRYWZJ7JiUC56kg4CnfK06oKeUWBnXICDptPPfUrR6k7yn1OfsIHcTUPnmwSx/LTX7TTMeeeNos93x6sc09kWem1vgs2cScFl6J5ee906TUeXtCoUJij8ZpYZLvtVQ4Q6IQujGmTWxwxzan2pZpTMBjm5eh2N+U5I3zAvfCTLr4wB6bG7k1SBLb2wkhdbYM1zw/D3X0nMiu1GX4ReqqMLIa0jBMxMlLyGqV6koaZ6G6zQmB7DKO9XVRoETAL2oU9NieTBjxga/F24YeljEr9H1vkDrKrtx8H3tH6UAr09q8XGMtychpirElZ+mqLeuQo+b7W8tuNJz4kpGMs8C8Aq5wUUK1i78dSRE/ri2Ly6J0yl5oIs/xd+fGaOciPV/lRqnSuuwcB+7ET/ueQ3P023DYpJJ4mw7psbmUDpSaN/GkIsVyS506lH25oWhgZYaLGU9ZpXcKhT+pTzoODRGY7+mFxlu9yWZHnl9s5JUm8qiK4PpSh4D1rSjeS+vH13hQh+zHVLQO3YptzkkTzYvAxp7UqVOsiRpHcOacGSMesBWwtEutuVqXaC8iJwjuMloWsqRBGivgeSA8U2NVVRx6WSTgTgT17sT8RPbIKIq36eOmDIUOlOqvlFi6k/uim46B75eQBLzG3ZdNim+id4Kee5phrXOfuz536ZKHzkvSsLdMaZ1u+rfUFy8KPQTzyOT4ReH4/CohASxK6rVHIqvxOhC+2BceutzBRqa8/IuaoWE7/DWF6BMAgK2icaGDSgbW0bl/Y8yGCSpa3sZtXiLeALD3FAu4xmbm+tYdT9z3Wrz/dK56obHGsgUAYBfQulKtaDPzyOP7riTec6XQQQCAraMi4CWbmTZpp219VxJv09PmJQBAL2hZ4KarFd6O+64o3pqhgwAAW0dTwPM3M98fvIr9dlQUb4P1DQCHhpqAd9nMbMZ9VxbvF1rRMgAAu4KmBW6y3Cj20Cp3eUNl8TaEDgLAIaIq4Dmbma8PrbJngNsknXribXCfAMAhom2BmyQr3FrfdvPSire1vH+qGtk3V7z7EgBgZ6gh4FFf88Z1YsVb4UadGLVPHQQA2ArFZ6H4WI3XB/OLZ/oe//U7c/n1nT7E24YO+g7SBwDYe2pY4CZk9drEnZ7EO1gOAIB9p4oFbl5Z4T9Xufg4j18RfQIAh0otC9xsOe7aivZ9xBsADpmaFri93eSHnutu5i4VIO4bAA6eagJuEjYzlVi6OG+tS4oBAPaCklvpU5hWEvBNavyUGG8AeFepaoEb/c3MmRNtThUEgHee2ha4cZby3YK/XzRcJPi1AQAcfVjgXTYzNycbPsSvDQDgp7qAm/TNzBcNF0nJdf0AAO8EfbhQTGQzc+5+j4sEACCDXixwc3Uzk9A/AIBC+rLALfeNMdedX5vQPwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA2E2MMf8HU5gcyYdDaYIAAAAASUVORK5CYII="
             class="bgg-logo" style="max-width:160px; display:block; margin:0 auto;">
        </a>''',
        unsafe_allow_html=True,
    )



# ── Tabs ───────────────────────────────────────────────────────────────────────
# A shared tier list link (?tl=…) opens on the Tiers tab
tab_collection, tab_compat, tab_mechanics, tab_challenges, tab_tiers = st.tabs(
    ["Collection", "Compare", "Mechanics", "Challenges", "Tiers"],
    default="Tiers" if st.query_params.get(tiers_tab.SHARE_PARAM) else None,
)

# ──────────────────────────────────────────────────────────────────────────────
# TAB 1 — Collection
# ──────────────────────────────────────────────────────────────────────────────
with tab_collection:
    st.markdown("### Your collection")

    if "collection" not in st.session_state or st.session_state["collection"].empty:
        st.info("Enter your BGG username in the sidebar and click **Load everything**.")
    else:
        df = st.session_state["collection"].copy()

        # Display option only: expansions never reach the other tabs (T10)
        exp_df = st.session_state.get("expansions", pd.DataFrame())
        show_exp = st.checkbox(
            f"Include expansions ({len(exp_df)})", value=False, key="coll_include_expansions",
            disabled=exp_df.empty,
            help="Show your expansions alongside base games on this tab. "
                 "Challenges, Compatibility and Mechanics always use base games only.",
        )
        if show_exp and not exp_df.empty:
            df = pd.concat([df, exp_df], ignore_index=True).sort_values("name").reset_index(drop=True)

        # ── Metrics ──
        owned_n   = int((df["status"] == "Owned").sum())
        prev_n    = int((df["status"] == "Prev. owned").sum())
        total_pl  = int(df["numplays"].sum())
        avg_r     = df["rating"].mean()
        metric_cards([
            ("Games owned", owned_n), ("Previously owned", prev_n),
            ("Total plays", f"{total_pl:,}"), ("Avg rating", f"{avg_r:.1f}" if pd.notna(avg_r) else "—"),
        ])

        # ── Filters & sort ──
        fc1, fc2, fc3, fc4 = st.columns([2, 2, 2, 2])
        with fc1:
            status_filter = st.multiselect(
                "Status", options=["Owned", "Prev. owned", "—"], placeholder="Pick a status",
                default=["Owned", "Prev. owned", "—"],
            )
        with fc2:
            sort_opt = st.selectbox(
                "Sort by",
                ["Name (A–Z)", "Rating ↓", "Plays ↓", "Year ↓", "Recently modified"],
            )
        with fc3:
            min_plays = st.number_input("Min plays", min_value=0, value=0, step=1)
        with fc4:
            rated_only = st.checkbox("Rated only", value=False)

        # Apply filters
        df_view = df[df["status"].isin(status_filter)].copy()
        if min_plays > 0:
            df_view = df_view[df_view["numplays"] >= min_plays]
        if rated_only:
            df_view = df_view[df_view["rating"].notna()]

        # Apply sort
        sort_map = {
            "Name (A–Z)":         ("name", True),
            "Rating ↓":           ("rating", False),
            "Plays ↓":            ("numplays", False),
            "Year ↓":             ("year_int", False),
            "Recently modified":  ("last_modified_dt", False),
        }
        sort_col, asc = sort_map[sort_opt]
        df_view = df_view.sort_values(sort_col, ascending=asc, na_position="last")

        # ── Table ──
        display = df_view[["objectid", "name", "year", "status", "rating", "numplays"]].copy()
        display["bgg_url"] = "https://boardgamegeek.com/boardgame/" + display["objectid"].astype(str)
        display = display[["bgg_url", "name", "year", "status", "rating", "numplays"]]
        display.columns = ["BGG", "Game", "Year", "Status", "Your rating", "Plays"]

        st.dataframe(
            display,
            width="stretch",
            hide_index=True,
            height=500,
            column_config={
                "BGG":  st.column_config.LinkColumn("BGG", display_text="Open", width="small"),
                "Game": st.column_config.TextColumn("Game"),
                "Year": st.column_config.TextColumn("Year", width="small"),
                "Status": st.column_config.TextColumn("Status", width="small"),
                "Your rating": st.column_config.NumberColumn("Rating", format="%.1f"),
                "Plays": st.column_config.NumberColumn("Plays", format="%d"),
            },
        )
        st.caption(f"Showing {len(df_view)} of {len(df)} items")

        # ── Collection charts ──
        st.markdown("")
        rated_df = df[df["rating"].notna()]
        played_df = df[df["numplays"] > 0]

        chart_col1, chart_col2 = st.columns(2)

        with chart_col1:
            st.markdown("##### Ratings distribution")
            if rated_df.empty:
                st.info("No rated games yet.")
            else:
                fig_hist = px.histogram(
                    rated_df, x="rating", nbins=18,
                    template=THEME["plotly_tmpl"],
                    color_discrete_sequence=[THEME["accent"]],
                )
                fig_hist.update_layout(
                    paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                    font_color=THEME["plot_font"], **CHART_TEXT, height=280,
                    xaxis_title="Your rating", yaxis_title="Games",
                    bargap=0.05, margin=dict(t=20, b=40, l=40, r=10),
                    showlegend=False,
                )
                fig_hist.update_traces(marker_line_color=THEME["plot_bg"], marker_line_width=1)
                _chart_axes(fig_hist)
                st.plotly_chart(fig_hist, width="stretch")

        with chart_col2:
            st.markdown("##### Most played games")
            if played_df.empty:
                st.info("No plays logged yet.")
            else:
                top_played = (
                    played_df.nlargest(15, "numplays")[["name", "numplays"]]
                    .sort_values("numplays", ascending=True)
                )
                fig_plays = px.bar(
                    top_played, x="numplays", y="name",
                    orientation="h", template=THEME["plotly_tmpl"],
                    color="numplays",
                    color_continuous_scale=[[0, THEME["empty"]], [1, THEME["accent"]]],
                )
                fig_plays.update_layout(
                    paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                    font_color=THEME["plot_font"], **CHART_TEXT, height=280,
                    xaxis_title="Plays", yaxis_title="",
                    coloraxis_showscale=False, showlegend=False,
                    margin=dict(t=20, b=40, l=10, r=10),
                )
                _chart_axes(fig_plays, ygrid=False)
                st.plotly_chart(fig_plays, width="stretch")

        # Owned games by publication year (clipped to >= 1990)
        _year_df = df[df["year_int"].notna() & (df["own"] == True)].copy()
        _year_df = _year_df[_year_df["year_int"] >= 1990]
        owned_by_year = (
            _year_df.groupby("year_int")
            .size()
            .reset_index()
            .rename(columns={"year_int": "Year", 0: "Owned games"})
            .sort_values("Year")
        )
        if not owned_by_year.empty:
            st.markdown("##### Owned games by publication year (since 1990)")
            fig_year = px.bar(
                owned_by_year, x="Year", y="Owned games",
                template=THEME["plotly_tmpl"],
                color="Owned games",
                color_continuous_scale=[[0, THEME["empty"]], [1, THEME["accent"]]],
            )
            fig_year.update_layout(
                paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                font_color=THEME["plot_font"], **CHART_TEXT, height=260,
                coloraxis_showscale=False, showlegend=False,
                margin=dict(t=20, b=40, l=40, r=10),
            )
            _chart_axes(fig_year, ygrid=True)
            st.plotly_chart(fig_year, width="stretch")


# ──────────────────────────────────────────────────────────────────────────────
# TAB 2 — Compatibility
# ──────────────────────────────────────────────────────────────────────────────
with tab_compat:
    st.markdown("### Collection compatibility")
    st.markdown("Compare your collection with a friend's — ratings, play counts, and taste overlap.")

    friend_user = st.text_input("Friend's BGG username", placeholder="Their BGG username")
    calc_btn = st.button("Calculate compatibility")

    if calc_btn:
        friend_user = friend_user.strip()
        if "collection" not in st.session_state or st.session_state["collection"].empty:
            st.warning("Load your own collection first via the sidebar.")
        elif not friend_user:
            st.warning("Enter your friend's username.")
        else:
            with st.spinner("Fetching friend's collection…"):
                try:
                    friend_col = fetch_collection(friend_user)
                except BGGError as e:
                    st.error(f"Couldn't load {friend_user}'s collection: {e}")
                    friend_col = pd.DataFrame()
                if not friend_col.empty:
                    ids_f = tuple(friend_col["objectid"].tolist())
                    try:
                        details_f = fetch_game_details(ids_f)
                    except Exception as e:
                        st.warning(f"Could not fetch game details: {e}")
                        details_f = pd.DataFrame()
                    if not details_f.empty:
                        name_map_f = details_f.drop_duplicates("objectid").set_index("objectid")
                        friend_col["name"] = friend_col["objectid"].apply(
                            lambda oid: name_map_f.loc[oid, "name"] if oid in name_map_f.index and name_map_f.loc[oid, "name"] else friend_col.loc[friend_col["objectid"]==oid,"name"].values[0]
                        )

            if friend_col.empty:
                st.error(f"Could not fetch collection for **{friend_user}**.")
            else:
                A = st.session_state["collection"]
                B = friend_col
                user_a = st.session_state["username"]

                # Merge on objectid only — names can differ between API responses
                full  = pd.merge(
                    A.drop(columns=["name"], errors="ignore"),
                    B.drop(columns=["name"], errors="ignore"),
                    on="objectid", suffixes=("_a","_b"), how="outer"
                )
                name_map = {**B.set_index("objectid")["name"].to_dict(),
                            **A.set_index("objectid")["name"].to_dict()}
                full["name"] = full["objectid"].map(name_map)
                inner = full[full["own_a"].notna() & full["own_b"].notna()]

                both_owned = inner[(inner["own_a"]) & (inner["own_b"])]

                # ── Correlation metrics ──
                r_corr = safe_corr(full["rating_a"], full["rating_b"])  # None: not enough variety

                full_played = full[(full["numplays_a"] > 0) & (full["numplays_b"] > 0)]
                p_corr = safe_corr(full_played["numplays_a"], full_played["numplays_b"])
                show_plays = full["numplays_a"].fillna(0).sum() > 0 and full["numplays_b"].fillna(0).sum() > 0

                r_label, r_key = taste_label(r_corr)
                r_color = INK[r_key]
                r_display = f"{r_corr:.2f}" if r_corr is not None else "N/A"
                p_display = f"{p_corr:.2f}" if p_corr is not None else "N/A"

                # ── Summary cards ──
                _base_cards = [
                    ("Games in common",     len(inner),    INK["text"]),
                    ("Games owned by both", len(both_owned), INK["text"]),
                    ("Rating correlation",  r_display,     r_color),
                    ("Taste match",         r_label,       r_color),
                ]
                if show_plays:
                    _base_cards.insert(3, ("Plays correlation", p_display, INK["text"]))
                metric_cards(_base_cards, small=True)

                # ── Charts ──
                if not inner.empty:
                    _tabs = ["Rating comparison"] + (["Plays heatmap"] if show_plays else [])
                    _tab_objs = st.tabs(_tabs)
                    chart_tab1 = _tab_objs[0]
                    chart_tab2 = _tab_objs[1] if show_plays else None

                    with chart_tab1:
                        # ── Rating distribution comparison ──────────────────
                        all_rated_a = st.session_state["collection"][["name","rating"]].dropna().copy()
                        all_rated_b = friend_col[["name","rating"]].dropna().copy()

                        col_dist, col_heat = st.columns(2)

                        with col_dist:
                            st.markdown(f"##### Rating distributions")
                            # Count ratings 1-10 for each user across full collection
                            dist_a = all_rated_a["rating"].round().astype(int).value_counts().reindex(range(1,11), fill_value=0)
                            dist_b = all_rated_b["rating"].round().astype(int).value_counts().reindex(range(1,11), fill_value=0)
                            # Normalise to % so different collection sizes are comparable
                            dist_a_pct = dist_a / dist_a.sum() * 100
                            dist_b_pct = dist_b / dist_b.sum() * 100

                            fig_dist = go.Figure()
                            fig_dist.add_trace(go.Bar(
                                x=list(range(1,11)), y=dist_a_pct.values,
                                name=user_a, marker_color=THEME["accent"], opacity=0.85,
                                hovertemplate="Rating %{x}: %{y:.1f}%<extra>" + user_a + "</extra>",
                            ))
                            fig_dist.add_trace(go.Bar(
                                x=list(range(1,11)), y=dist_b_pct.values,
                                name=friend_user, marker_color=THEME["friend"], opacity=0.85,
                                hovertemplate="Rating %{x}: %{y:.1f}%<extra>" + friend_user + "</extra>",
                            ))
                            fig_dist.update_layout(
                                barmode="group",
                                template=THEME["plotly_tmpl"],
                                paper_bgcolor=THEME["plot_paper"],
                                plot_bgcolor=THEME["plot_bg"],
                                font_color=THEME["plot_font"], **CHART_TEXT,
                                height=320,
                                xaxis=dict(title="Rating", tickvals=list(range(1,11))),
                                yaxis=dict(title="% of rated games"),
                                legend=dict(orientation="h", y=1.05),
                                margin=dict(t=10, b=40, l=40, r=10),
                            )
                            _chart_axes(fig_dist)
                            st.plotly_chart(fig_dist, width="stretch")
                            # Avg rating callout
                            st.caption(
                                f"Avg: **{user_a}** {all_rated_a['rating'].mean():.2f} · "
                                f"**{friend_user}** {all_rated_b['rating'].mean():.2f}"
                            )

                        with col_heat:
                            st.markdown(f"##### Rating agreement heatmap")
                            rated_inner = inner.dropna(subset=["rating_a","rating_b"]).copy()
                            if rated_inner.empty:
                                st.info("No shared rated games.")
                            else:
                                # Build 10×10 count matrix
                                rated_inner["ra"] = rated_inner["rating_a"].round().astype(int).clip(1,10)
                                rated_inner["rb"] = rated_inner["rating_b"].round().astype(int).clip(1,10)
                                heat = (
                                    rated_inner.groupby(["ra","rb"])
                                    .size().reset_index(name="count")
                                )
                                # Pivot to full 10×10 grid
                                heat_pivot = (
                                    heat.pivot(index="rb", columns="ra", values="count")
                                    .reindex(index=range(1,11), columns=range(1,11))
                                    .fillna(0).astype(int)
                                )
                                # Build hover text matrix
                                hover = heat_pivot.apply(
                                    lambda col: col.apply(
                                        lambda v: f"{v} game{'s' if v!=1 else ''}" if v > 0 else ""
                                    )
                                )
                                fig_heat = go.Figure(go.Heatmap(
                                    z=heat_pivot.values,
                                    x=list(range(1,11)),
                                    y=list(range(1,11)),
                                    text=hover.values,
                                    texttemplate="%{text}",
                                    colorscale=[[0,THEME["bg"]],[0.01,THEME["empty"]],[1,THEME["accent"]]],
                                    showscale=False,
                                    hovertemplate=(
                                        f"{user_a}: %{{x}}<br>"
                                        f"{friend_user}: %{{y}}<br>"
                                        "%{text}<extra></extra>"
                                    ),
                                ))
                                # Diagonal guide
                                fig_heat.add_shape(
                                    type="line", x0=0.5, x1=10.5, y0=0.5, y1=10.5,
                                    line=dict(color=THEME["axis_color"], dash="dot", width=1)
                                )
                                fig_heat.update_layout(
                                    template=THEME["plotly_tmpl"],
                                    paper_bgcolor=THEME["plot_paper"],
                                    plot_bgcolor=THEME["plot_bg"],
                                    font_color=THEME["plot_font"], **CHART_TEXT,
                                    height=320,
                                    xaxis=dict(title=f"{user_a} rating", tickvals=list(range(1,11)), dtick=1),
                                    yaxis=dict(title=f"{friend_user} rating", tickvals=list(range(1,11)), dtick=1),
                                    margin=dict(t=10, b=50, l=60, r=10),
                                )
                                st.plotly_chart(fig_heat, width="stretch")
                                st.caption("Cells on the diagonal = same rating. Above = friend rated higher, below = you rated higher.")

                    if show_plays and chart_tab2 is not None:
                      with chart_tab2:
                        # ── Plays heatmap (log-binned) ──────────────────────
                        played_inner = inner[
                            (inner["numplays_a"] > 0) | (inner["numplays_b"] > 0)
                        ].copy()
                        if played_inner.empty:
                            st.info("No shared played games to plot.")
                        else:
                            st.markdown("##### Play count comparison — diverging bar")
                            max_a = played_inner["numplays_a"].max() or 1
                            max_b = played_inner["numplays_b"].max() or 1
                            played_inner["norm_a"] =  played_inner["numplays_a"] / max_a
                            played_inner["norm_b"] = -played_inner["numplays_b"] / max_b
                            played_inner["abs_delta"] = (played_inner["norm_a"] - played_inner["norm_b"]).abs()
                            top25 = played_inner.nlargest(25, "abs_delta").sort_values("norm_a")

                            fig_plays = go.Figure()
                            fig_plays.add_trace(go.Bar(
                                name=user_a, y=top25["name"], x=top25["norm_a"],
                                orientation="h", marker_color=THEME["accent"],
                                customdata=top25["numplays_a"],
                                hovertemplate="%{y}: %{customdata} plays<extra>" + user_a + "</extra>",
                            ))
                            fig_plays.add_trace(go.Bar(
                                name=friend_user, y=top25["name"], x=top25["norm_b"],
                                orientation="h", marker_color=THEME["friend"],
                                customdata=top25["numplays_b"],
                                hovertemplate="%{y}: %{customdata} plays<extra>" + friend_user + "</extra>",
                            ))
                            fig_plays.add_vline(x=0, line_color=THEME["axis_color"], line_width=1)
                            fig_plays.update_layout(
                                barmode="overlay",
                                template=THEME["plotly_tmpl"],
                                paper_bgcolor=THEME["plot_paper"],
                                plot_bgcolor=THEME["plot_bg"],
                                font_color=THEME["plot_font"], **CHART_TEXT,
                                height=max(380, len(top25) * 24),
                                title="Who plays each game more — top 25 most lopsided",
                                xaxis=dict(
                                    tickformat=".0%", tickvals=[-1,-0.5,0,0.5,1],
                                    ticktext=[f"← {friend_user}","50%","Equal","50%",f"{user_a} →"],
                                    zeroline=True, zerolinecolor=THEME["axis_color"],
                                ),
                                yaxis_title="",
                                legend=dict(orientation="h", y=1.05),
                                margin=dict(l=10, r=10, t=50),
                            )
                            _chart_axes(fig_plays, xgrid=True, ygrid=False)
                            st.plotly_chart(fig_plays, width="stretch")
                            st.caption("Bars normalised to each person's most-played game. Hover for actual counts.")

                # ── Shared games table with deltas ──
                st.markdown("#### All shared games")
                if inner.empty:
                    st.info("No games in common.")
                else:
                    if show_plays:
                        table = inner[["name","rating_a","numplays_a","rating_b","numplays_b"]].copy()
                        table["Δ Rating"] = (table["rating_a"] - table["rating_b"]).round(1)
                        table["Δ Plays"]  = (table["numplays_a"] - table["numplays_b"]).astype("Int64")
                        table.columns = ["Game", f"{user_a} Rating", f"{user_a} Plays", f"{friend_user} Rating", f"{friend_user} Plays", "Δ Rating", "Δ Plays"]
                        st.dataframe(table, width="stretch", hide_index=True,
                            column_config={f"{user_a} Rating": st.column_config.NumberColumn(format="%.1f"), f"{friend_user} Rating": st.column_config.NumberColumn(format="%.1f"), "Δ Rating": st.column_config.NumberColumn(format="%.1f")})
                    else:
                        table = inner[["name","rating_a","rating_b"]].copy()
                        table["Δ Rating"] = (table["rating_a"] - table["rating_b"]).round(1)
                        table.columns = ["Game", f"{user_a} Rating", f"{friend_user} Rating", "Δ Rating"]
                        st.dataframe(table, width="stretch", hide_index=True,
                            column_config={f"{user_a} Rating": st.column_config.NumberColumn(format="%.1f"), f"{friend_user} Rating": st.column_config.NumberColumn(format="%.1f"), "Δ Rating": st.column_config.NumberColumn(format="%.1f")})

                # ── Each-only games ──
                owned_ids_a = set(A.loc[A["own"] == True, "objectid"])
                owned_ids_b = set(B.loc[B["own"] == True, "objectid"])
                only_a_mask = full["objectid"].isin(owned_ids_a) & ~full["objectid"].isin(owned_ids_b)
                only_a = full[only_a_mask][["name","rating_a","numplays_a"]].copy()
                only_a.columns = ["Game", "Your rating", "Your plays"]
                only_b_mask = full["objectid"].isin(owned_ids_b) & ~full["objectid"].isin(owned_ids_a)
                only_b = full[only_b_mask][["name","rating_b","numplays_b"]].copy()
                only_b.columns = ["Game", "Their rating", "Their plays"]

                # Games played only by A — across ALL games in the outer join,
                # not just shared ones. Covers: played but not owned, unlogged by friend, etc.
                played_only_a = full[
                    (full["numplays_a"].fillna(0) > 0) & (full["numplays_b"].fillna(0) == 0)
                ][["name","numplays_a","rating_a"]].copy()
                played_only_a.columns = ["Game", "Your plays", "Your rating"]

                # Games played only by B — same logic
                played_only_b = full[
                    (full["numplays_b"].fillna(0) > 0) & (full["numplays_a"].fillna(0) == 0)
                ][["name","numplays_b","rating_b"]].copy()
                played_only_b.columns = ["Game", "Their plays", "Their rating"]

                col_exp1, col_exp2 = st.columns(2)
                with col_exp1:
                    with st.expander(f"Only in your collection ({len(only_a)})"):
                        st.dataframe(only_a.sort_values("Game"), width="stretch", hide_index=True)
                    with st.expander(f"Only played by you ({len(played_only_a)})"):
                        st.dataframe(played_only_a.sort_values("Your plays", ascending=False), width="stretch", hide_index=True)
                with col_exp2:
                    with st.expander(f"Only in {friend_user}'s collection ({len(only_b)})"):
                        st.dataframe(only_b.sort_values("Game"), width="stretch", hide_index=True)
                    with st.expander(f"Only played by {friend_user} ({len(played_only_b)})"):
                        st.dataframe(played_only_b.sort_values("Their plays", ascending=False), width="stretch", hide_index=True)


# ──────────────────────────────────────────────────────────────────────────────
# TAB 3 — Mechanics Explorer
# ──────────────────────────────────────────────────────────────────────────────
with tab_mechanics:
    st.markdown("### Mechanics explorer")

    # Onboarding banner
    st.markdown("""
    <div class="note-box">
      <strong>How it works:</strong> Pick a game you've played or want to explore.
      The app finds all other games in your collection that share its mechanics —
      so if you enjoyed the <em>hand management</em> in Terraforming Mars, you can
      find lighter or quicker games in your shelf that use the same mechanic.
      Use <strong>Show me games that are…</strong> to surface unplayed games, highly-rated ones,
      or lighter introductory titles.
    </div>
    """, unsafe_allow_html=True)

    if "collection" not in st.session_state or st.session_state["collection"].empty:
        st.info("Load your collection first via the sidebar.")
    else:
        owned_df = st.session_state["collection"].query("own == True").sort_values("name")

        col_left, col_right = st.columns([2, 1])
        with col_left:
            selected_game = st.selectbox(
                "Choose a game to explore",
                owned_df["name"].tolist(),
                help="The app will find other games in your collection sharing its mechanics.",
            )
            num_results = st.slider("Max results per mechanic", 1, 15, 3)
            sort_by = st.selectbox(
                "Show me games that are…",
                [
                    "Lighter (lower weight)",
                    "Shorter (playing time)",
                    "Highest rated on BGG",
                    "Least played by me (heavier games only)",
                ],
                help="Controls how results are ranked within each mechanic.",
            )

        find_btn = st.button("Find similar games")

        if find_btn and selected_game:
            coll = st.session_state["collection"].query("own == True")
            owned_ids = tuple(coll["objectid"].tolist())

            # Fetch on demand — @st.cache_data (1 hour, BGG_CACHE_TTL) avoids repeat API calls.
            if "game_details" not in st.session_state or st.session_state["game_details"].empty:
                n_chunks = max(1, (len(owned_ids) + THING_BATCH - 1) // THING_BATCH)
                with st.spinner(f"Fetching mechanics for {len(owned_ids)} games ({n_chunks} requests, ~{n_chunks*2}s)…"):
                    try:
                        details = details_with_progress(owned_ids, "your owned games")
                        if not details.empty:
                            st.session_state["game_details"] = details
                        else:
                            details = pd.DataFrame()
                    except Exception as e:
                        st.error(f"Could not fetch game details: {e}")
                        details = pd.DataFrame()
            else:
                details = st.session_state["game_details"]

            # Fallback: selected game missing due to a dropped rate-limited chunk
            sel_id_check = coll.loc[coll["name"] == selected_game, "objectid"]
            sel_id_check = int(sel_id_check.iloc[0]) if not sel_id_check.empty else -1
            if not details.empty and sel_id_check > 0 and sel_id_check not in details["objectid"].values:
                with st.spinner(f"Re-fetching details for {selected_game}…"):
                    try:
                        single = fetch_game_details((sel_id_check,))
                        if not single.empty:
                            details = pd.concat([details, single], ignore_index=True)
                            st.session_state["game_details"] = details
                    except Exception:
                        pass

            if details.empty:
                st.warning("No game details available — try clicking Find again.")
            else:
                plays_df = coll[["objectid","numplays"]].copy()
                details  = details.merge(plays_df, on="objectid", how="left")

                sel_id         = coll.loc[coll["name"] == selected_game, "objectid"]
                sel_id         = int(sel_id.iloc[0]) if not sel_id.empty else -1
                main_game      = details[details["objectid"] == sel_id]
                main_mechanics = set(main_game["mechanic"].unique()) - {""}

                if not main_mechanics:
                    st.warning(f"No mechanics found for **{selected_game}** on BGG.")
                else:
                    # ── Game header ──
                    thumb       = main_game["thumbnail"].iloc[0] if not main_game.empty else ""
                    main_weight = main_game["avgweight"].iloc[0] if not main_game.empty else 0
                    main_year   = main_game["year"].iloc[0] if not main_game.empty else ""
                    main_bgg    = main_game["baverage"].iloc[0] if not main_game.empty else 0
                    main_time   = main_game["playingtime"].iloc[0] if not main_game.empty else 0

                    col_img, col_info = st.columns([1, 3])
                    with col_img:
                        if thumb:
                            st.image(thumb, width=140)
                    with col_info:
                        st.markdown(f"#### {selected_game} ({main_year})")
                        metric_cards([
                            ("BGG rating", f"{main_bgg:.1f}" if main_bgg else "—"),
                            ("Weight", f"{main_weight:.1f}" if main_weight else "—"),
                            ("Play time", f"{int(main_time)} min" if main_time else "—"),
                        ])
                        st.markdown(
                            "**Mechanics:** " +
                            " ".join(f'<span class="tag">{m}</span>' for m in sorted(main_mechanics)),
                            unsafe_allow_html=True,
                        )

                    st.markdown("---")

                    other = details[
                        (details["objectid"] != sel_id)
                        & (details["mechanic"].isin(main_mechanics))
                        & (details["mechanic"] != "")
                    ].copy()

                    if other.empty:
                        st.info("No other games in your collection share these mechanics.")
                    else:
                        if sort_by == "Lighter (lower weight)":
                            grouped = top_per_group(other, "mechanic", "avgweight", num_results)
                            show_cols = ["name","mechanic","avgweight","baverage","playingtime"]
                            rename    = {"name":"Game","mechanic":"Mechanic","avgweight":"Weight","baverage":"BGG rating","playingtime":"Play time"}
                        elif sort_by == "Shorter (playing time)":
                            grouped = top_per_group(other, "mechanic", "playingtime", num_results)
                            show_cols = ["name","mechanic","playingtime","avgweight","baverage"]
                            rename    = {"name":"Game","mechanic":"Mechanic","playingtime":"Play time","avgweight":"Weight","baverage":"BGG rating"}
                        elif sort_by == "Highest rated on BGG":
                            grouped = top_per_group(other, "mechanic", "baverage", num_results, largest=True)
                            show_cols = ["name","mechanic","baverage","avgweight","playingtime"]
                            rename    = {"name":"Game","mechanic":"Mechanic","baverage":"BGG rating","avgweight":"Weight","playingtime":"Play time"}
                        else:  # Least played
                            other_heavy = other[other["avgweight"] > main_weight]
                            if other_heavy.empty:
                                st.info("No heavier games share these mechanics. Showing all instead.")
                                other_heavy = other
                            grouped = top_per_group(other_heavy, "mechanic", "numplays", num_results)
                            show_cols = ["name","mechanic","numplays","avgweight","baverage"]
                            rename    = {"name":"Game","mechanic":"Mechanic","numplays":"Your plays","avgweight":"Weight","baverage":"BGG rating"}

                        result = grouped[show_cols].drop_duplicates(subset=["name","mechanic"]).rename(columns=rename)

                        # Add BGG link column using objectid from other
                        oid_map = other.drop_duplicates("name").set_index("name")["objectid"].to_dict()
                        result.insert(0, "BGG", result["Game"].map(
                            lambda g: f"https://boardgamegeek.com/boardgame/{oid_map.get(g, '')}"
                        ))

                        st.markdown(f"#### {len(result['Game'].unique())} games share mechanics with {selected_game}")
                        st.dataframe(
                            result, width="stretch", hide_index=True,
                            column_config={
                                "BGG":        st.column_config.LinkColumn("BGG", display_text="Open", width="small"),
                                "Weight":     st.column_config.NumberColumn(format="%.1f"),
                                "BGG rating": st.column_config.NumberColumn(format="%.1f"),
                            },
                        )

                    # Unique mechanics callout
                    covered      = set(other["mechanic"].unique()) if not other.empty else set()
                    unique_mechs = main_mechanics - covered
                    if unique_mechs:
                        st.markdown("**Mechanics unique to this game in your collection:**")
                        st.markdown(
                            " ".join(f'<span class="tag">{m}</span>' for m in sorted(unique_mechs)),
                            unsafe_allow_html=True,
                        )

                    # ── Mechanic overlap chart ──
                    if not other.empty:
                        mech_counts = (
                            other[other["mechanic"] != ""]
                            .groupby("mechanic")["name"]
                            .nunique()
                            .reset_index()
                            .rename(columns={"name": "Games sharing mechanic"})
                            .sort_values("Games sharing mechanic", ascending=True)
                        )
                        fig_m = px.bar(
                            mech_counts, x="Games sharing mechanic", y="mechanic",
                            orientation="h", template=THEME["plotly_tmpl"],
                            title="How many of your games share each mechanic",
                            color="Games sharing mechanic",
                            color_continuous_scale=[[0,THEME["empty"]],[1,THEME["accent"]]],
                        )
                        fig_m.update_layout(
                            paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                            font_color=THEME["plot_font"], **CHART_TEXT, showlegend=False,
                            coloraxis_showscale=False,
                            yaxis_title="", xaxis_title="Games in your collection",
                            height=max(300, len(mech_counts) * 32),
                            margin=dict(l=10, r=10),
                        )
                        _chart_axes(fig_m, xgrid=True, ygrid=False)
                        st.plotly_chart(fig_m, width="stretch")


# ──────────────────────────────────────────────────────────────────────────────
# TAB 4 — Challenges
# ──────────────────────────────────────────────────────────────────────────────
# ──────────────────────────────────────────────────────────────────────────────
# TAB 5 — Tiers (drawn before Challenges, which ends the script with st.stop())
# ──────────────────────────────────────────────────────────────────────────────
class _TiersApi:
    """The BGG helpers the Tiers tab uses (the token stays here, on the server)."""
    fetch_game_details = staticmethod(lambda ids, progress=None: fetch_game_details(ids, progress=progress))
    check_user = staticmethod(lambda name: check_user(name))


with tab_tiers:
    with tab_guard("The tier list"):
        tiers_tab.render(_TiersApi, lambda board, games, key: None)

with tab_challenges:
    st.markdown("### BGG challenges")

    if "collection" not in st.session_state or st.session_state["collection"].empty:
        st.info("Load your collection first via the sidebar.")
        keep_challenge_state(None)
        guild_footer()
        st.stop()  # the Challenges tab is the last thing on the page
    ch = challenge_picker()
    keep_challenge_state(ch)
    with tab_guard(CHALLENGES[ch][1]):
        coll = st.session_state["collection"]
        username_ch = st.session_state.get("username", "")


        # ── PLAY CALENDAR ─────────────────────────────────────────────────────
        if ch == "calendar":
            challenge_header(ch)
            cal_set = challenge_settings(
                "cal", show=["start", "end"],
                defaults={"start": dt.date(2020, 1, 1), "end": dt.date.today()},
                labels={"start": "Fetch plays from", "end": "Fetch plays until"},
                extra=lambda: {"target": st.number_input(
                    "Plays per date", min_value=1, max_value=10, value=3, step=1, key="calp_target",
                    help="A missing date is completed once it has this many plays in the challenge.",
                )},
                note="Track which **day-month combinations** you've ever logged a play on, "
                "across all years. The goal: cover every day of the calendar (366 combinations).",
            )
            with settings_box("cal"):
                calp_target = cal_set["target"]
                st.markdown("**The challenge**")
                st.caption(
                    "Missing dates are the day-months with no play logged before the challenge start, any "
                    "year (Feb 29 included). A date is completed when it reaches the plays per date."
                )
                _y = dt.date.today().year
                c1, c2, c3 = st.columns(3)
                with c1:
                    calp_start = st.date_input("Challenge start", dt.date(_y, 1, 1), key="calp_start",
                                               min_value=CHALLENGE_MIN_DATE, format="YYYY/MM/DD")
                with c2:
                    calp_end = st.date_input("Challenge end", dt.date(_y, 12, 31), key="calp_end",
                                             min_value=CHALLENGE_MIN_DATE, max_value=dt.date(_y + 5, 12, 31),
                                             format="YYYY/MM/DD")
                with c3:
                    calp_share = st.number_input("Goal: % of missing days", min_value=1, max_value=100,
                                                 value=50, step=5, key="calp_share")

                def _calp_post_settings():
                    intro = post_intro("calp")
                    st.caption("Badges: " + " · ".join(f"{CAL_BADGE_LEGEND[k]} = {v}" for k, v in CAL_BADGES.items()))
                    badges = {}
                    for col, k in zip(st.columns(2), CAL_BADGES):
                        with col:
                            badges[k] = st.number_input(CAL_BADGE_LEGEND[k], min_value=1, value=CAL_BADGES[k],
                                                        step=1, key=f"calp_badge_{k}")
                    return {"intro": intro, "badges": badges}
            if load_button("Load No Date Without Play", "btn_calendar"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    plays_df = plays_in_period(
                        st.session_state["all_plays"], cal_set["start"], cal_set["end"]
                    )

                    if plays_df.empty:
                        st.info("No plays found in this date range.")
                    else:
                        # Extract month (1-12) and day (1-31) — ignore year
                        plays_df["month"] = plays_df["date"].dt.month
                        plays_df["day"]   = plays_df["date"].dt.day
                        plays_df["mmdd"]  = plays_df["date"].dt.strftime("%m-%d")

                        # Count distinct day-month combos played (across all years)
                        played_mmdds = plays_df["mmdd"].unique()

                        # Build a full 366-day spine (use 2024 as reference — it's a leap year)
                        all_mmdds = pd.DataFrame({
                            "ref_date": pd.date_range("2024-01-01", "2024-12-31", freq="D")
                        })
                        all_mmdds["mmdd"]    = all_mmdds["ref_date"].dt.strftime("%m-%d")
                        all_mmdds["month"]   = all_mmdds["ref_date"].dt.month
                        all_mmdds["day"]     = all_mmdds["ref_date"].dt.day
                        all_mmdds["label"]   = all_mmdds["ref_date"].dt.strftime("%b %d")
                        all_mmdds["played"]  = all_mmdds["mmdd"].isin(played_mmdds).astype(int)

                        # Count plays per mmdd across all years
                        plays_per_mmdd = (
                            plays_df.groupby("mmdd").size()
                            .reset_index().rename(columns={0: "total_plays"})
                        )
                        all_mmdds = all_mmdds.merge(plays_per_mmdd, on="mmdd", how="left").fillna({"total_plays": 0})
                        all_mmdds["total_plays"] = all_mmdds["total_plays"].astype(int)

                        days_covered  = int(all_mmdds["played"].sum())
                        days_missing  = 366 - days_covered
                        total_plays_n = int(plays_df.shape[0])

                        metric_cards([
                            ("Days covered", f"{days_covered} / 366"),
                            ("Days missing", days_missing),
                            ("Total plays fetched", f"{total_plays_n:,}"),
                        ])

                        # Calendar heatmap: x = day-of-month, y = month (inverted)
                        fig_cal = px.scatter(
                            all_mmdds,
                            x="day", y="month",
                            color="total_plays",
                            hover_data={"label": True, "total_plays": True, "day": False, "month": False},
                            color_continuous_scale=[[0,THEME["empty"]],[0.01,THEME["empty"]],[1,THEME["accent"]]],
                            template=THEME["plotly_tmpl"],
                        )
                        fig_cal.update_traces(
                            marker=dict(size=16, symbol="square"),
                            hovertemplate="<b>%{customdata[0]}</b><br>Total plays: %{customdata[1]}<extra></extra>",
                        )
                        month_names = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
                        fig_cal.update_layout(
                            paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_paper"],
                            font_color=THEME["plot_font"], **CHART_TEXT, height=400,
                            xaxis=dict(title="Day", tickmode="linear", tick0=1, dtick=1, showgrid=False),
                            yaxis=dict(
                                title="", autorange="reversed",
                                tickvals=list(range(1,13)), ticktext=month_names,
                                showgrid=False,
                            ),
                            coloraxis_colorbar=dict(title="Plays", thickness=10),
                            margin=dict(l=50, r=20, t=20, b=40),
                        )
                        st.plotly_chart(fig_cal, width="stretch")
                        st.caption("Each cell = a day-month combo. Color = total plays logged on that date across all years. Grey = never played.")

                        # Missing days table
                        missing = all_mmdds[all_mmdds["played"] == 0][["label"]].copy()
                        missing.columns = ["Date (any year)"]
                        if not missing.empty:
                            with st.expander(f"Missing day-month combos ({len(missing)})"):
                                st.dataframe(missing, width="stretch", hide_index=True)

                    # BGG post for the No Date Without Play challenge (its own period, all plays)
                    calp_days = play_calendar_days(
                        st.session_state["all_plays"], calp_start, calp_end, int(calp_target)
                    )
                    calp_goal = play_calendar_goal(len(calp_days), int(calp_share) / 100)
                    st.markdown(
                        f"**Challenge {calp_start.year}:** {int(calp_days['done'].sum())} / {calp_goal} "
                        f"missing dates with {int(calp_target)}+ plays in the challenge "
                        f"({len(calp_days)} missing dates at the start)."
                    )
                    post_box(
                        lambda cfg: build_play_calendar_post(calp_days, int(calp_target), calp_goal,
                                                             cfg["intro"], cfg["badges"]),
                        f"play_calendar_{calp_start.year}.txt", "calp_post",
                        settings=_calp_post_settings,
                    )

        # ── CENTURIES (Decades / Centuries / Millennia = Archaeologist), T26 ─────
        if ch == "centuries":
            challenge_header(ch)
            cen_set = challenge_settings(
                "cen", show=["start", "end", "scope", "ranking", "exclusions"],
                defaults={"scope": SCOPE_PLAYED}, games=coll,
                note="Play a game from every band of the BGG ranking in the period: **Centuries** "
                "(1–100, 101–200, … down to rank 2000 by default), **Decades** (10-rank bands "
                "in the top 100) or **Millennia** (1,001–2,000, 2,001–3,000, … and everything "
                "deeper: the Archaeologist challenge). Every band is listed, even with no "
                "games in your scope. Played games you don't own count too.",
            )
            with settings_box("cen"):
                c1, c2, c3 = st.columns(3)
                with c1:
                    cen_kind = st.radio(
                        "Bands", list(BAND_KINDS), index=1, horizontal=True, key="cen_kind",
                        help="Millennia is the Archaeologist challenge.",
                    )
                with c2:
                    cen_last = st.number_input(
                        "Down to rank", min_value=BAND_KINDS[cen_kind][0] * 2, step=BAND_KINDS[cen_kind][0],
                        value=BAND_KINDS[cen_kind][2], key=f"cen_last_{cen_kind}",
                        help="Last band's lowest rank. Millennia adds one open band for every game below it.",
                    )
                with c3:
                    cen_per = st.number_input(
                        "Games per band", min_value=1, max_value=5, step=1,
                        value=2 if cen_kind == BAND_MILLENNIA else 1, key=f"cen_per_{cen_kind}",
                        help="e.g. 2 for the Junior Archaeologist (2 games from each millennium).",
                    )
                cen_snap = rank_snapshot_for(cen_set["ranking"], cen_set["start"])
            if load_button("Load Centuries", "btn_centuries"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    _ap = st.session_state["all_plays"]
                    scope_cen = apply_rank_snapshot(apply_exclusions(
                        games_in_scope(coll, _ap, cen_set["scope"], need_details=True),
                        cen_set["exclusions"],
                    ), cen_snap)
                    cen_prog = centuries_progress(
                        scope_cen, _ap, rank_bands(cen_kind, int(cen_last)),
                        cen_set["start"], cen_set["end"], per_band=int(cen_per),
                    )
                    cen_sum = centuries_summary(cen_prog, int(cen_per))
                    if "rank" not in scope_cen or not scope_cen["rank"].notna().any():
                        st.info("No ranked games in this scope.")
                    metric_cards([
                        ("Bands covered", f"{cen_sum['covered']} / {cen_sum['bands']}"),
                        ("Games placed", f"{cen_sum['placed']} / {cen_sum['needed']}"),
                        ("Bands left", cen_sum["bands"] - cen_sum["covered"]),
                    ])
                    if cen_sum["done"]:
                        done_line(f"Every band covered ({cen_kind}).")
                    cen_tbl = pd.DataFrame({
                        "Rank band": cen_prog["label"],
                        "Played": cen_prog["n_played"].astype(int),
                        "Covered": cen_prog["covered"].map({True: "Yes", False: "No"}),
                        "Games played": cen_prog["played_names"].map(lambda x: ", ".join(x) or "—"),
                        "Options in scope": cen_prog["candidate_names"].map(
                            lambda x: ", ".join(x[:8]) + (f" … (+{len(x) - 8})" if len(x) > 8 else "") or "—"
                        ),
                    })
                    fig_cent = px.bar(
                        cen_tbl, x="Rank band", y="Played", hover_data={"Games played": True},
                        template=THEME["plotly_tmpl"], color="Played",
                        color_continuous_scale=[[0, THEME["empty"]], [1, THEME["accent"]]],
                    )
                    fig_cent.update_layout(
                        paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                        font_color=THEME["plot_font"], **CHART_TEXT, height=320,
                        xaxis_tickangle=-60, coloraxis_showscale=False, margin=dict(t=20, b=80),
                    )
                    _chart_axes(fig_cent)
                    st.plotly_chart(fig_cent, width="stretch")
                    st.dataframe(cen_tbl, width="stretch", hide_index=True)
                    post_box(
                        lambda cen_intro: build_centuries_post(cen_prog, cen_kind, int(cen_per), cen_intro),
                        f"{'archaeologist' if cen_kind == BAND_MILLENNIA else cen_kind.lower()}"
                        f"_{cen_set['start'].year}.txt", "cen_post",
                        settings=lambda: post_intro("cen"),
                    )
        # ── PLAY PURGE ────────────────────────────────────────────────────────
        if ch == "purge":
            challenge_header(ch)
            purge_set = challenge_settings(
                "purge", show=["scope", "exclusions", "play_count"], games=coll,
                note="Find owned games not played since a cutoff date — "
                "candidates to play again or to sell. Fetches your full play history.",
            )
            with settings_box("purge"):
                c0, c1, c2 = st.columns(3)
                with c0:
                    purge_year = int(st.number_input(
                        "Challenge year", min_value=2001, max_value=dt.date.today().year + 5,
                        value=default_challenge_year(dt.date.today()), step=1, key="purge_year",
                        help="Next year in December (to prepare the list), otherwise this year.",
                    ))
                with c1:
                    purge_mode = st.radio("Cutoff", ["Not played in the last N years", "Custom date"],
                                          horizontal=True, key="purge_mode")
                with c2:
                    if purge_mode == "Custom date":
                        purge_cutoff = st.date_input(
                            "Not played since (cutoff)", dt.date(purge_year - 2, 12, 31),
                            key=f"purge_cutoff_date_{purge_year}", min_value=CHALLENGE_MIN_DATE,
                            format="YYYY/MM/DD",
                        )
                    else:
                        purge_n = st.number_input("N years", min_value=1, max_value=30, value=1, step=1,
                                                  key="purge_n",
                                                  help=f"Last play on or before Dec 31 of (challenge year − N − 1): "
                                                       f"1 = not played in {purge_year - 1}.")
                        purge_cutoff = purge_cutoff_date(int(purge_n), purge_year).date()
                        st.caption(f"Cutoff: {purge_cutoff:%Y/%m/%d} (no plays since then).")
                st.caption(
                    "The list (and its post) holds the games in scope that, when the challenge starts, haven't "
                    "been played since the cutoff, grouped by the year of their last play."
                )
                _y = purge_year
                c1, c2, c3 = st.columns(3)
                with c1:
                    pp_start = st.date_input("Challenge start", dt.date(_y, 1, 1), key=f"pp_start_{_y}",
                                             min_value=CHALLENGE_MIN_DATE, format="YYYY/MM/DD")
                with c2:
                    pp_end = st.date_input("Challenge end", dt.date(_y, 12, 31), key=f"pp_end_{_y}",
                                           min_value=CHALLENGE_MIN_DATE, max_value=dt.date(_y + 5, 12, 31),
                                           format="YYYY/MM/DD")
                with c3:
                    pp_goal = st.number_input("Goal (games to play, 0 = half the list)", min_value=0,
                                              value=0, step=1, key="pp_goal")

            if load_button("Run Play Purge", "btn_purge"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    plays_purge = st.session_state["all_plays"].copy()

                    # One list for the screen and the BGG post: the games in scope, filtered by
                    # lifetime plays before the challenge starts, not played since the cutoff then.
                    owned_purge = apply_exclusions(
                        games_in_scope(coll, plays_purge, purge_set["scope"]), purge_set["exclusions"]
                    )[["objectid","name"]].copy()
                    owned_purge = filter_by_play_count(
                        owned_purge, counts_at(plays_purge, pd.Timestamp(pp_start) - pd.Timedelta(days=1)),
                        purge_set["min_plays"], purge_set["max_plays"], purge_set["include_unplayed"],
                    )[["objectid","name"]]
                    pp_list = play_purge_list(owned_purge, plays_purge, purge_cutoff, pp_start, pp_end)

                    purge_candidates = pd.DataFrame({
                        "BGG": bgg_url(pp_list["objectid"]),
                        "Game": pp_list["name"],
                        "Last played": pp_list["last_play"].dt.strftime("%Y/%m/%d").fillna("Never"),
                        "Played in the challenge": pp_list["played"].map({True: "Yes", False: ""}),
                    })
                    _goal = int(pp_goal) or -(-len(pp_list) // 2)
                    _played = int(pp_list["played"].sum())
                    metric_cards([
                        ("Games on the list", len(pp_list)),
                        ("Goal", _goal),
                        (f"Played in {pp_start.year}", _played),
                        ("Still to play", max(_goal - _played, 0)),
                    ])
                    st.markdown(f"**{len(purge_candidates)} games** not played since {purge_cutoff} "
                                f"(as of the challenge start, {pp_start}):")
                    st.dataframe(
                        purge_candidates, width="stretch", hide_index=True,
                        column_config={
                            "BGG": st.column_config.LinkColumn("BGG", display_text="Open", width="small"),
                        },
                    )

                    # BGG post: the same list
                    post_box(lambda pp_intro: build_play_purge_post(pp_list, _goal, pp_intro),
                             f"play_purge_{pp_start.year}.txt", "pp_post",
                             settings=lambda: post_intro("pp"))

        # ── FIVE AND DIME (T11, T12) ─────────────────────────────────────────
        if ch == "fivedimes":
            challenge_header(ch)

            fd_set = challenge_settings(
                "fd", show=["start", "end", "historical", "scope", "exclusions", "play_count"],
                defaults={"historical": True},  # lifetime version by default (Luis, 2026-11-29)
                games=coll,
                note="Bring your games up to **5** or **10** plays. "
                "**Historical off:** counts plays between the start and end dates. "
                "**Historical on:** shows which games *reached* 5 or 10 lifetime plays "
                "during the period (games already there before the start don't count again).",
            )
            with settings_box("fd"):
                fd_targets = sorted(st.multiselect(
                    "Targets", [5, 10], default=[5, 10], key="fd_targets",
                    help="Lifetime play counts to look for when historical plays are on.",
                ))
                if not fd_set["historical"]:
                    fd_target = st.number_input(
                        "Play target per game", min_value=1, value=5, step=1, key="fd_target"
                    )

                # T12: level presets (games that reached 5 and 10 plays)
                fd_level_names = list(FIVE_AND_DIME_LEVELS) + [FD_OBSESSED, FD_CUSTOM]
                lc1, lc2, lc3 = st.columns(3)
                with lc1:
                    fd_level = st.selectbox(
                        "Level", fd_level_names, index=1, key="fd_level",
                        help="Easy: 5 games to 5 or 10 plays · Normal: 5 to 5 and 5 to 10 · "
                             "Hard: 10 to 5 or 10 · Extreme: 10 to 5 and 10 to 10 · "
                             "Obsessed: your own number of games to 5, or every played game to 5.",
                    )
                fd_custom_count, fd_custom_mode, fd_obsessed_all = None, "or", False
                if fd_level == FD_OBSESSED:
                    with lc2:
                        fd_obsessed_all = st.radio(
                            "Obsessed goal", ["A number of games to 5", "All played games to 5"],
                            key="fd_obsessed_goal",
                        ) == "All played games to 5"
                    if not fd_obsessed_all:
                        with lc3:
                            fd_custom_count = st.number_input(
                                "Games to 5 plays", min_value=1, value=20, step=1, key="fd_obsessed_count"
                            )
                elif fd_level == FD_CUSTOM:
                    with lc2:
                        fd_custom_count = st.number_input(
                            "Games per target", min_value=1, value=5, step=1, key="fd_custom_count"
                        )
                    with lc3:
                        fd_custom_mode = "and" if st.radio(
                            "Need", ["5 plays or 10 plays", "5 plays and 10 plays"], key="fd_custom_mode",
                        ).endswith("and 10 plays") else "or"

                def _fd_post_settings():
                    intro = post_intro("fd")
                    st.caption("Microbadge IDs used in the post.")
                    badges = {}
                    for _col, (_bk, _bl) in zip(st.columns(4), FD_BADGE_LEGEND.items()):
                        with _col:
                            badges[_bk] = int(st.number_input(
                                _bl, min_value=1, step=1, value=FD_BADGES[_bk], key=f"fd_badge_{_bk}"
                            ))
                    return {"intro": intro, "badges": badges}
            if load_button("Load Five and Dime", "btn_fd"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                elif fd_set["historical"] and not fd_targets:
                    st.warning("Pick at least one target (5 or 10).")
                else:
                    _ap = st.session_state["all_plays"]
                    owned_fd = apply_exclusions(
                        games_in_scope(coll, _ap, fd_set["scope"]), fd_set["exclusions"]
                    )[["objectid","name"]].copy()
                    # Play-count filter always uses lifetime plays (today), whatever the dates
                    owned_fd = filter_by_play_count(
                        owned_fd, counts_at(_ap),
                        fd_set["min_plays"], fd_set["max_plays"], fd_set["include_unplayed"],
                    )[["objectid","name"]]
                    names_fd = owned_fd.set_index("objectid")["name"]
                    scope_label = "Total owned" if fd_set["scope"] == SCOPE_OWNED else "Total in scope"
                    period_txt = f"{fd_set['start']} → {fd_set['end']}"

                    if fd_set["historical"]:
                        # T11: which games reached 5 / 10 lifetime plays in the period
                        ms = milestones_in_period(
                            _ap, owned_fd["objectid"], fd_set["start"], fd_set["end"],
                            sorted(set(fd_targets) | {5, 10}),
                        )
                        _played = ms["plays_at_end"] > 0
                        fd_counts = (
                            int(ms["reached_5"].sum()), int(ms["reached_10"].sum()),
                            (int((ms["plays_at_end"] >= 5).sum()), int(_played.sum())),
                        )
                        ms["name"] = ms["objectid"].map(names_fd)
                        ms["bgg_url"] = bgg_url(ms["objectid"])

                        metric_cards(
                            [(f"Reached {t}", int(ms[f"reached_{t}"].sum())) for t in fd_targets]
                            + [(scope_label, len(ms))]
                        )
                        st.caption(f"Period: {period_txt}. Plays before = lifetime plays up to the day before the start.")
                        fd_level_summary(fd_level, fd_counts, fd_custom_count, fd_custom_mode,
                                         fd_obsessed_all, fd_set["historical"])

                        for t in fd_targets:
                            hit = ms[ms[f"reached_{t}"]].sort_values(f"date_{t}")
                            st.markdown(f"##### Reached {t} plays in the period ({len(hit)})")
                            if hit.empty:
                                st.caption(f"No game reached {t} lifetime plays in this period.")
                                continue
                            show = hit[["bgg_url","name","plays_before","plays_at_end",f"date_{t}"]].copy()
                            show[f"date_{t}"] = show[f"date_{t}"].dt.strftime("%Y/%m/%d")
                            show.columns = ["BGG","Game","Plays before","Plays at end",f"Date of play {t}"]
                            st.dataframe(show, width="stretch", hide_index=True,
                                         column_config={"BGG": LINK_COL})

                        _ms_t = ms.copy()
                        _ms_t["next_target"] = pd.array([None] * len(_ms_t), dtype="Int64")
                        for _t in reversed(fd_targets):
                            _ms_t["next_target"] = _ms_t["next_target"].mask(_ms_t["plays_at_end"] < _t, _t)
                        _ms_t["to_go"] = (_ms_t["next_target"] - _ms_t["plays_at_end"]).astype("Int64")
                        close = closest_to_targets(_ms_t, n=15)
                        st.markdown(f"##### Closest to {' or '.join(map(str, fd_targets))}")
                        if close.empty:
                            st.caption("Every game in scope has reached every target.")
                        else:
                            show = close[["bgg_url","name","plays_at_end","next_target","to_go"]].copy()
                            show.columns = ["BGG","Game","Plays at end","Next target","Plays to go"]
                            st.dataframe(show, width="stretch", hide_index=True,
                                         column_config={"BGG": LINK_COL})
                    else:
                        plays_fd = plays_in_period(_ap, fd_set["start"], fd_set["end"])
                        plays_counts = counts_in_period(plays_fd).rename("plays_in_range")
                        fd_df = owned_fd.copy()
                        fd_df["plays_in_range"] = map_counts(fd_df["objectid"], plays_counts)
                        fd_df["progress"] = (fd_df["plays_in_range"] / fd_target * 100).clip(upper=100).round(1)
                        fd_df["remaining"] = (fd_target - fd_df["plays_in_range"]).clip(lower=0)
                        fd_df["bgg_url"] = bgg_url(fd_df["objectid"])

                        _pr = fd_df["plays_in_range"]
                        fd_counts = (
                            int((_pr >= 5).sum()), int((_pr >= 10).sum()),
                            (int((_pr >= 5).sum()), int((_pr > 0).sum())),
                        )
                        completed = int((fd_df["plays_in_range"] >= fd_target).sum())
                        in_progress = int(((fd_df["plays_in_range"] > 0) & (fd_df["plays_in_range"] < fd_target)).sum())
                        not_started = int((fd_df["plays_in_range"] == 0).sum())

                        metric_cards([
                            ("Completed", completed), ("In progress", in_progress),
                            ("Not started", not_started), (scope_label, len(fd_df)),
                        ])
                        st.caption(f"Period: {period_txt}.")
                        fd_level_summary(fd_level, fd_counts, fd_custom_count, fd_custom_mode,
                                         fd_obsessed_all, fd_set["historical"])

                        # Progress donut
                        fig_donut = go.Figure(go.Pie(
                            labels=["Completed", "In progress", "Not started"],
                            values=[completed, in_progress, not_started],
                            hole=0.6,
                            marker_colors=[THEME["accent"], THEME["friend"], THEME["card_border"]],
                            textinfo="label+percent",
                        ))
                        fig_donut.update_layout(
                            paper_bgcolor=THEME["plot_paper"], font_color=THEME["plot_font"], **CHART_TEXT,
                            height=280, showlegend=False,
                            margin=dict(t=10, b=10),
                            annotations=[dict(text=f"{completed}/{len(fd_df)}", x=0.5, y=0.5,
                                              font=dict(size=22, color=THEME["accent"]), showarrow=False)],
                        )
                        st.plotly_chart(fig_donut, width="stretch")

                        display_fd = fd_df.sort_values("plays_in_range", ascending=False)[
                            ["bgg_url","name","plays_in_range","remaining","progress"]
                        ].copy()
                        display_fd.columns = ["BGG","Game","Plays","Remaining","Progress %"]
                        st.dataframe(
                            display_fd, width="stretch", hide_index=True,
                            column_config={
                                "BGG": LINK_COL,
                                "Progress %": st.column_config.ProgressColumn(
                                    "Progress", format="%.0f%%", min_value=0, max_value=100
                                ),
                            },
                        )

                    # BGG post export: same scope / exclusions / play-count filter as above
                    ms_post = milestones_in_period(
                        _ap, owned_fd["objectid"], fd_set["start"], fd_set["end"], [5, 10]
                    )
                    ms_post["name"] = ms_post["objectid"].map(names_fd)
                    post_box(
                        lambda cfg: build_five_and_dime_post(
                            ms_post, fd_level, fd_targets or [5, 10], badges=cfg["badges"],
                            custom_count=fd_custom_count, custom_mode=fd_custom_mode,
                            obsessed_all=fd_obsessed_all, intro=cfg["intro"],
                            year=(fd_set["start"].year
                                  if (fd_set["start"].month, fd_set["start"].day) == (1, 1)
                                  and fd_set["end"] == dt.date(fd_set["start"].year, 12, 31) else None),
                        ),
                        f"five_and_dime_{fd_set['start'].year}.txt", "fd_post",
                        settings=_fd_post_settings,
                    )

        # ── PLAYED EACH YEAR ─────────────────────────────────────────────────
        if ch == "byyear":
            challenge_header(ch)

            py_set = challenge_settings(
                "py", show=["start", "end", "scope", "exclusions"],
                defaults={"start": dt.date(2020, 1, 1), "end": dt.date.today()},
                labels={"start": "Start date", "end": "End date"},
                games=coll,
                note="How many times did you play each game, year by year?",
            )
            with settings_box("py"):
                c1, c2, c3 = st.columns(3)
                with c1:
                    py_year = int(st.number_input(
                        "Challenge year", min_value=2001, max_value=dt.date.today().year + 5,
                        value=default_challenge_year(dt.date.today()), step=1, key="py_year",
                        help="Streak = consecutive years with a play, ending the year before (all your "
                             "plays, not only the dates above). Default: next year in December, else this year.",
                    ))
                with c2:
                    py_min_streak = int(st.number_input(
                        f"Streak ≥ (years up to {py_year - 1})", min_value=0, value=0, step=1, key="py_min_streak",
                        help="0 = every game.",
                    ))
                with c3:
                    st.markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
                    py_not_yet = st.checkbox(f"Only games not played yet in {py_year}", value=False,
                                             key="py_not_yet")

                def _py_post_settings():
                    c1, c2 = st.columns(2)
                    with c1:
                        n = int(st.number_input(
                            "Streak of N years", min_value=1, value=4, step=1, key="py_post_n",
                            help=f"The post lists the games played every year for N+ years up to {py_year - 1}.",
                        ))
                    with c2:
                        m = int(st.number_input(
                            "At least M games (0 = all of them)", min_value=0, value=0, step=1, key="py_post_m",
                        ))
                    return {"n": n, "m": m, **post_settings("py")}
            if load_button("Load year breakdown", "btn_peryear"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    _ap = st.session_state["all_plays"]
                    plays_py = plays_in_period(_ap, py_set["start"], py_set["end"])

                    if plays_py.empty:
                        st.info("No plays found in this date range.")
                    else:
                        owned_py = apply_exclusions(
                            games_in_scope(coll, _ap, py_set["scope"]), py_set["exclusions"]
                        )[["objectid","name"]].copy()
                        plays_py["year"] = plays_py["date"].dt.year
                        plays_py_owned = plays_py[plays_py["objectid"].isin(owned_py["objectid"])]

                        yearly = (
                            plays_py_owned.groupby(["objectid","game_name","year"])
                            .size()
                            .reset_index()
                            .rename(columns={0: "plays"})
                        )
                        # Replace BGG name with original name from collection
                        name_map = coll.set_index("objectid")["name"].to_dict()
                        yearly["game_name"] = yearly["objectid"].map(name_map).fillna(yearly["game_name"])

                        pivot = (
                            yearly.pivot_table(
                                index=["objectid","game_name"],
                                columns="year",
                                values="plays",
                                aggfunc="sum",
                            )
                            .fillna(0)
                            .astype(int)
                            .reset_index()
                        )
                        pivot.columns = [str(c) for c in pivot.columns]
                        pivot["Total"] = pivot.drop(columns=["objectid","game_name"]).sum(axis=1)
                        pivot = pivot.sort_values("Total", ascending=False)
                        pivot = pivot.rename(columns={"game_name": "Game"})

                        year_cols = [c for c in pivot.columns if c.isdigit()]

                        # Each year cell shows that year's play count, blank when not played
                        pivot_display = pivot[["Game"] + year_cols].copy()
                        for yr in year_cols:
                            pivot_display[yr] = pivot_display[yr].apply(lambda v: str(int(v)) if v > 0 else "")

                        # Streak (consecutive years up to last year, all plays) and this year's plays
                        _scope_plays = _ap[_ap["objectid"].isin(owned_py["objectid"])]
                        _streaks = play_streaks(_scope_plays, py_year - 1)
                        _this_year = set(_scope_plays.loc[_scope_plays["date"].dt.year == py_year, "objectid"].astype(int))
                        pivot_display.insert(1, "Streak", map_counts(pivot["objectid"].astype(int), _streaks))
                        pivot_display.insert(2, f"Played in {py_year}",
                                             pivot["objectid"].astype(int).isin(_this_year).map({True: "Yes", False: "—"}))
                        # Years played count
                        pivot_display.insert(3, "Years played",
                            pivot[year_cols].gt(0).sum(axis=1).astype(int))

                        _keep = pivot_display["Streak"] >= py_min_streak
                        if py_not_yet:
                            _keep &= ~pivot["objectid"].astype(int).isin(_this_year)
                        pivot_display = pivot_display[_keep].sort_values(
                            ["Streak", "Years played"], ascending=False, kind="stable")
                        _py_ids = set(pivot["objectid"].astype(int))
                        metric_cards([
                            ("Games played", len(_py_ids)),
                            (f"Longest streak to {py_year - 1}", int(_streaks.reindex(list(_py_ids)).max())
                             if _py_ids and _streaks.reindex(list(_py_ids)).notna().any() else 0),
                            (f"Played in {py_year}", len(_py_ids & _this_year)),
                            (f"Still to play in {py_year}", len(_py_ids - _this_year)),
                        ])
                        st.caption(f"{len(pivot_display)} games"
                                   + (f" with a streak of {py_min_streak}+ years" if py_min_streak else "")
                                   + (f", not played yet in {py_year}" if py_not_yet else "") + ".")

                        st.dataframe(
                            pivot_display, width="stretch", hide_index=True,
                            column_config={
                                "Streak": st.column_config.NumberColumn(
                                    "Streak", format="%d", help=f"Consecutive years played up to {py_year - 1}"),
                                "Years played": st.column_config.NumberColumn("Years played", format="%d"),
                                **{yr: st.column_config.TextColumn(yr, width="small") for yr in year_cols},
                            },
                        )

                        # Bar chart: games played per year
                        games_per_year = pivot[year_cols].gt(0).sum().reset_index()
                        games_per_year.columns = ["Year", "Distinct games played"]
                        fig_py = px.bar(
                            games_per_year, x="Year", y="Distinct games played",
                            template=THEME["plotly_tmpl"],
                            color="Distinct games played",
                            color_continuous_scale=[[0,THEME["empty"]],[1,THEME["accent"]]],
                            title="Distinct games played per year",
                        )
                        fig_py.update_layout(
                            paper_bgcolor=THEME["plot_paper"], plot_bgcolor=THEME["plot_bg"],
                            font_color=THEME["plot_font"], **CHART_TEXT, height=280,
                            coloraxis_showscale=False,
                            margin=dict(t=40, b=40),
                        )
                        _chart_axes(fig_py)
                        st.plotly_chart(fig_py, width="stretch")
                        _py_names = dict(zip(owned_py["objectid"].astype(int), owned_py["name"]))
                        post_box(lambda cfg: build_played_each_year_post(
                            _streaks, _this_year, _py_names, py_year, cfg["n"], cfg["m"] or None,
                            cfg["intro"], cfg["links"], cfg["star"], cfg["nostar"]),
                            f"played_each_year_{py_year}.txt", "py_post", settings=_py_post_settings)

        # ── NxN (T13) ─────────────────────────────────────────────────────────
        if ch == "nxn":
            challenge_header(ch)
            nxn_set = challenge_settings(
                "nxn", show=["start", "end", "scope", "exclusions"],
                defaults={"scope": SCOPE_PLAYED}, games=coll,
                note="Play **N different games N times each** during the period "
                "(the classic 10x10 is 100 plays). Only plays between the start and end dates count.",
            )
            with settings_box("nxn"):
                nc1, nc2 = st.columns(2)
                with nc1:
                    nxn_n = int(st.number_input("N", min_value=1, max_value=50, value=10, step=1, key="nxn_n"))
                with nc2:
                    nxn_mode = st.radio(
                        "Games", [NXN_AUTO, NXN_DECLARED], horizontal=True, key="nxn_mode",
                        help="Auto: your N most-played games in the period. Declared: you pick the N games.",
                    )
                _nxn_pool = None
                nxn_declared = None
                if nxn_mode == NXN_DECLARED:
                    _ap_n = st.session_state.get("all_plays")
                    _nxn_pool = apply_exclusions(
                        games_in_scope(coll, _ap_n, nxn_set["scope"]), nxn_set["exclusions"]
                    )
                    _nxn_names = _nxn_pool.drop_duplicates("objectid").set_index("objectid")["name"].to_dict()
                    nxn_declared = st.multiselect(
                        f"Your {nxn_n} games", sorted(_nxn_names, key=lambda i: str(_nxn_names[i]).lower()),
                        format_func=lambda i: _nxn_names.get(i, str(i)), max_selections=nxn_n,
                        key="nxn_declared", placeholder=f"Pick the {nxn_n} games you declared",
                    )

            if load_button("Load NxN", "btn_nxn"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                elif nxn_mode == NXN_DECLARED and not nxn_declared:
                    st.warning(f"Pick your {nxn_n} games first.")
                else:
                    _ap = st.session_state["all_plays"]
                    pool = apply_exclusions(
                        games_in_scope(coll, _ap, nxn_set["scope"]), nxn_set["exclusions"]
                    )
                    names_n = pool.drop_duplicates("objectid").set_index("objectid")["name"]
                    prog = nxn_progress(
                        _ap, pool["objectid"], nxn_set["start"], nxn_set["end"], nxn_n,
                        declared=nxn_declared if nxn_mode == NXN_DECLARED else None,
                    )
                    prog["name"] = prog["objectid"].map(names_n).fillna(prog["objectid"].astype(str))
                    summ = nxn_summary(prog, nxn_n)

                    metric_cards([
                        ("Games complete", f"{summ['games_done']}/{nxn_n}"),
                        ("Plays", f"{summ['counted']}/{summ['total']}"),
                        ("Plays to go", summ["to_go"]),
                        ("Progress", f"{summ['pct']:.0f}%"),
                    ])
                    st.caption(f"Period: {nxn_set['start']} → {nxn_set['end']}.")
                    if summ["complete"]:
                        done_line(f"{nxn_n}x{nxn_n} complete!")
                    if len(prog) < nxn_n:
                        st.info(f"Only {len(prog)} game(s) so far: play {nxn_n - len(prog)} more different game(s).")

                    st.markdown(f"##### {nxn_n}×{nxn_n} grid")
                    grid = [(f"{r.name} ({r.plays})", r.counted, nxn_n) for r in prog.itertuples()]
                    grid += [("—", 0, nxn_n)] * (nxn_n - len(prog))
                    square_rows(grid)

                    st.markdown("##### Games")
                    show = prog.assign(
                        bgg_url=bgg_url(prog["objectid"]),
                        pct=(prog["counted"] / nxn_n * 100).round(1),
                    )[["bgg_url", "name", "plays", "to_go", "pct"]]
                    show.columns = ["BGG", "Game", "Plays in period", "Plays to go", "Progress %"]
                    st.dataframe(
                        show, width="stretch", hide_index=True,
                        column_config={
                            "BGG": LINK_COL,
                            "Progress %": st.column_config.ProgressColumn(
                                "Progress", format="%.0f%%", min_value=0, max_value=100
                            ),
                        },
                    )
                    post_box(lambda nxn_post: build_nxn_post(prog, nxn_n, nxn_post["intro"], nxn_post["links"],
                                                             nxn_post["star"], nxn_post["nostar"]),
                             f"nxn_{nxn_n}x{nxn_n}_{nxn_set['start'].year}.txt", "nxn_post",
                             settings=lambda: post_settings("nxn"))

        # ── STAIRCASE (T14) ───────────────────────────────────────────────────
        if ch == "stair":
            challenge_header(ch)
            sc_set = challenge_settings(
                "sc", show=["start", "end", "historical", "scope", "exclusions"],
                defaults={"scope": SCOPE_PLAYED}, games=coll,
                labels={"historical": "Count historical plays (Lifetime Staircase)"},
                note="Play game A once, game B twice, game C three times… up to N "
                "(a size-10 staircase is 55 plays). Your first staircase must be at least 10 steps. "
                "Created by Keith Koskie; see the "
                "[post generator](https://github.com/vkkoskie/staircase-challenge).",
            )
            with settings_box("sc"):
                sc_life = bool(sc_set["historical"])
                c1, c2 = st.columns(2)
                with c1:
                    sc_n = int(st.number_input("Size N", min_value=1, max_value=40, value=10, step=1, key="sc_n"))
                with c2:
                    sc_mode = st.selectbox(
                        "Mode", SC_MODES, key="sc_mode",
                        help="Casual: your most-played games fill the steps. Intermediate: declared games, "
                             "each counting from the day you declared it. Hardcore: declared games, reordered "
                             "by plays. Antithetical: declared games stay on the step you give them.",
                    )
                if sc_life:
                    _ap_l = st.session_state.get("all_plays")
                    _pool_l = apply_exclusions(games_in_scope(coll, _ap_l, sc_set["scope"]), sc_set["exclusions"])
                    _life_c = (counts_at(_ap_l, sc_set["end"]) if _ap_l is not None and not _ap_l.empty
                               else pd.Series(dtype="int64"))
                    _life_c = _life_c[_life_c.index.isin(_pool_l["objectid"])]
                    follow_default("sc_top", int(_life_c.max()) if len(_life_c) else 1)
                    sc_top = int(st.number_input(
                        "Top step to aim for", min_value=1, step=1, key="sc_top",
                        help="Starts at your most-played game's lifetime plays. Type a higher number to aim "
                             "for a taller staircase.",
                    ))
                    st.caption("Lifetime Staircase: games by lifetime plays (up to the end date), most-played "
                               "on the top step. Size and mode don't apply.")
                elif sc_n < 10:
                    st.caption("Your first staircase must be at least 10 steps; extra ones can be smaller.")

                sc_declared, sc_dates, sc_steps = None, None, None
                sc_valid = True
                if sc_mode != SC_CASUAL:
                    _sc_pool = apply_exclusions(
                        games_in_scope(coll, st.session_state.get("all_plays"), sc_set["scope"]),
                        sc_set["exclusions"],
                    )
                    _sc_names = _sc_pool.drop_duplicates("objectid").set_index("objectid")["name"].to_dict()
                    sc_declared = st.multiselect(
                        f"Your {sc_n} declared games", sorted(_sc_names, key=lambda i: str(_sc_names[i]).lower()),
                        format_func=lambda i: _sc_names.get(i, str(i)), max_selections=sc_n, key="sc_declared",
                        placeholder=f"Pick the {sc_n} games you declared",
                    )
                    if sc_declared and sc_mode == SC_INTERMEDIATE:
                        _ed = st.data_editor(
                            pd.DataFrame({"objectid": sc_declared,
                                          "Game": [_sc_names.get(i, str(i)) for i in sc_declared],
                                          "Declared on": [sc_set["start"]] * len(sc_declared)}),
                            column_config={
                                "objectid": None,
                                "Game": st.column_config.TextColumn(disabled=True),
                                "Declared on": st.column_config.DateColumn(required=True, format="YYYY/MM/DD"),
                            },
                            hide_index=True, width="stretch", key="sc_dates_editor",
                        )
                        sc_dates = dict(zip(_ed["objectid"], _ed["Declared on"]))
                    if sc_declared and sc_mode == SC_ANTITHETICAL:
                        _ed = st.data_editor(
                            pd.DataFrame({"objectid": sc_declared,
                                          "Game": [_sc_names.get(i, str(i)) for i in sc_declared],
                                          "Step": list(range(sc_n, sc_n - len(sc_declared), -1))}),
                            column_config={
                                "objectid": None,
                                "Game": st.column_config.TextColumn(disabled=True),
                                "Step": st.column_config.NumberColumn(min_value=1, max_value=sc_n, step=1, required=True),
                            },
                            hide_index=True, width="stretch", key="sc_steps_editor",
                        )
                        sc_steps = dict(zip(_ed["objectid"], _ed["Step"].astype(int)))
                        if len(set(sc_steps.values())) < len(sc_steps):
                            sc_valid = False
                            st.warning("Two games are on the same step: give each game its own step.")

            if load_button("Load Staircase", "btn_sc"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                elif sc_life:
                    names_l = _pool_l.drop_duplicates("objectid").set_index("objectid")["name"]
                    life = lifetime_staircase(_life_c, sc_top)
                    life["name"] = life["objectid"].map(names_l)
                    _gaps = life.loc[~life["filled"], "step"]
                    metric_cards([
                        ("Steps filled", f"{int(life['filled'].sum())}/{sc_top}"),
                        ("First gap", int(_gaps.iloc[0]) if len(_gaps) else "—"),
                        ("Largest complete staircase", largest_staircase(_life_c)),
                    ])
                    if life["filled"].all():
                        done_line(f"Lifetime Staircase complete up to step {sc_top}!")
                    show = life.assign(bgg_url=life["objectid"].map(
                        lambda i: None if pd.isna(i) else f"https://boardgamegeek.com/boardgame/{int(i)}"),
                        ok=life["filled"].map({True: "Yes", False: "No"}))[
                        ["step", "ok", "bgg_url", "name", "plays", "needed"]]
                    show.columns = ["Step", "Filled", "BGG", "Game", "Lifetime plays", "Plays to go"]
                    st.dataframe(show, width="stretch", hide_index=True, column_config={"BGG": LINK_COL})
                    post_box(lambda sc_post: build_lifetime_staircase_post(
                                 life, sc_post["intro"], sc_post["links"], sc_post["star"], sc_post["nostar"]),
                             f"lifetime_staircase_{sc_set['end'].year}.txt", "sc_life_post",
                             settings=lambda: post_settings("sc"))
                elif sc_mode != SC_CASUAL and not sc_declared:
                    st.warning("Declare your games first.")
                elif not sc_valid:
                    st.warning("Fix the steps first: each game needs its own step.")
                else:
                    _ap = st.session_state["all_plays"]
                    pool = apply_exclusions(
                        games_in_scope(coll, _ap, sc_set["scope"]), sc_set["exclusions"]
                    )
                    names_sc = pool.drop_duplicates("objectid").set_index("objectid")["name"]
                    prog = staircase_progress(
                        _ap, pool["objectid"], sc_set["start"], sc_set["end"], sc_n, sc_mode,
                        declared=sc_declared, declared_dates=sc_dates, steps=sc_steps,
                    )
                    prog["name"] = prog["objectid"].map(names_sc)
                    prog.loc[prog["objectid"].isna(), "name"] = "—"
                    summ = staircase_summary(prog, sc_n)
                    if sc_mode == SC_CASUAL:
                        # Casual: any game in scope can fill a step
                        _period_counts = counts_in_period(_ap, sc_set["start"], sc_set["end"])
                        best = largest_staircase(_period_counts[_period_counts.index.isin(pool["objectid"])])
                    else:
                        # Declared modes: only the declared games (Intermediate counts from each
                        # game's declaration date, as on the steps)
                        best = largest_staircase(prog.loc[prog["objectid"].notna(), "plays"])

                    metric_cards([
                        ("Steps full", f"{summ['steps_full']}/{sc_n}"),
                        ("Plays", f"{summ['counted']}/{summ['total']}"),
                        ("Plays to go", summ["to_go"]),
                        ("Largest completed", best),
                    ])
                    st.caption(
                        f"Period: {sc_set['start']} → {sc_set['end']}. Largest completed = the biggest "
                        "staircase your plays in the period already make, using "
                        + ("every game in scope." if sc_mode == SC_CASUAL else "your declared games only.")
                    )
                    if summ["complete"]:
                        done_line(f"Size-{sc_n} staircase complete!")

                    st.markdown("##### Staircase")
                    square_rows([
                        (f"{r.step}. {r.name} ({r.plays})", r.counted, r.step) for r in prog.itertuples()
                    ])

                    st.markdown("##### Steps")
                    show = prog.assign(
                        bgg_url=prog["objectid"].map(
                            lambda i: None if pd.isna(i) else f"https://boardgamegeek.com/boardgame/{int(i)}"
                        )
                    )[["step", "bgg_url", "name", "plays", "needed"]]
                    show.columns = ["Step", "BGG", "Game", "Plays", "Needed"]
                    st.dataframe(show, width="stretch", hide_index=True,
                                 column_config={"BGG": LINK_COL})
                    post_box(lambda sc_post: build_staircase_post(
                                 prog, sc_n, sc_post["intro"], sc_post["links"], sc_post["star"], sc_post["nostar"]),
                             f"staircase_{sc_n}_{sc_set['start'].year}.txt", "sc_post",
                             settings=lambda: post_settings("sc"))

        # ── H-INDEX (T15) ─────────────────────────────────────────────────────
        if ch == "hindex":
            challenge_header(ch)
            hi_set = challenge_settings(
                "hi", show=["start", "end", "historical", "scope", "exclusions", "play_count"],
                defaults={"historical": True, "scope": SCOPE_PLAYED},
                labels={"start": "Challenge start date (for h at the start)",
                        "end": "Count plays up to"},
                games=coll,
                note="Your h-index is the largest **h** where your h-th most-played game has at least "
                "**h** plays (23, 21, 18, 9, 3 → h = 4). Lifetime plays count by default.",
            )
            with settings_box("hi"):
                hi_target_in = int(st.number_input(
                    "Target h (0 = next level)", min_value=0, value=0, step=1, key="hi_target"
                ))

            if load_button("Load H-Index", "btn_hi"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    _ap = st.session_state["all_plays"]
                    pool = apply_exclusions(
                        games_in_scope(coll, _ap, hi_set["scope"]), hi_set["exclusions"]
                    )[["objectid", "name"]]
                    pool = filter_by_play_count(
                        pool, counts_at(_ap),
                        hi_set["min_plays"], hi_set["max_plays"], hi_set["include_unplayed"],
                    )[["objectid", "name"]].drop_duplicates("objectid")
                    names_hi = pool.set_index("objectid")["name"]
                    ids = pool["objectid"].astype(int)

                    if hi_set["historical"]:
                        now_c = counts_at(_ap, hi_set["end"])
                        start_c = counts_at(_ap, pd.Timestamp(hi_set["start"]) - pd.Timedelta(days=1))
                    else:
                        now_c = counts_in_period(_ap, hi_set["start"], hi_set["end"])
                        start_c = pd.Series(dtype="int64")
                    now_c = now_c.reindex(ids, fill_value=0)
                    start_c = start_c.reindex(ids, fill_value=0)
                    h_now, h_start = h_index(now_c), h_index(start_c)
                    hi_target = hi_target_in or (h_now + 1)
                    plan = h_index_plan(now_c, hi_target)
                    plan["name"] = plan["objectid"].map(names_hi)
                    need = int(plan["needed"].sum())

                    metric_cards([
                        ("h now", h_now),
                        ("h at start", h_start if hi_set["historical"] else "—"),
                        ("Target", hi_target),
                        ("Plays needed", need if len(plan) == hi_target else "—"),
                    ])
                    st.caption(
                        ("Lifetime plays up to " if hi_set["historical"] else "Plays from the start date up to ")
                        + f"{hi_set['end']}."
                        + (f" h at the start = lifetime plays before {hi_set['start']}."
                           if hi_set["historical"] else "")
                    )
                    if len(plan) < hi_target:
                        st.warning(
                            f"Only {len(plan)} game(s) in scope, so h = {hi_target} can't be reached. "
                            "Widen the scope or include unplayed games."
                        )
                    elif need == 0:
                        done_line(f"You've reached h = {hi_target}.")

                    st.markdown(f"##### Games to play next for h = {hi_target}")
                    todo = plan[plan["needed"] > 0]
                    if todo.empty:
                        st.caption("Nothing left to play for this target.")
                    else:
                        score_table(todo, [("Rank", "rank"), ("Game", "name"),
                                           ("Plays", "plays"), ("Plays needed", "needed")],
                                    name_col="name", need_col="needed")

                    # Plays by rank, with the line y = rank
                    ranked = now_c.sort_values(ascending=False)
                    top = ranked.head(max(30, 2 * max(h_now, hi_target) + 5))
                    chart = pd.DataFrame({
                        "rank": range(1, len(top) + 1), "plays": top.values,
                        "game": [names_hi.get(i, str(i)) for i in top.index],
                    })
                    chart["in_h"] = chart["plays"] >= chart["rank"]
                    fig_hi = go.Figure()
                    fig_hi.add_bar(
                        x=chart["rank"], y=chart["plays"], customdata=chart["game"],
                        marker_color=[THEME["accent"] if v else THEME["card_border"] for v in chart["in_h"]],
                        hovertemplate="#%{x} %{customdata}: %{y} plays<extra></extra>", name="Plays",
                    )
                    fig_hi.add_scatter(
                        x=chart["rank"], y=chart["rank"], mode="lines", name="y = rank",
                        line=dict(color=THEME["axis_color"], dash="dot", width=2),
                    )
                    fig_hi.update_layout(
                        template=THEME["plotly_tmpl"], paper_bgcolor=THEME["plot_paper"],
                        plot_bgcolor=THEME["plot_bg"], font_color=THEME["plot_font"], **CHART_TEXT, height=340,
                        margin=dict(t=30, b=40), xaxis_title="Rank", yaxis_title="Plays",
                        yaxis_range=[0, max(int(chart["plays"].head(1).max() if len(chart) else 1),
                                            len(chart)) * 1.05 if len(chart) else 1],
                        showlegend=False, title="Plays by rank (blue bars count towards h)",
                    )
                    _chart_axes(fig_hi)
                    st.plotly_chart(fig_hi, width="stretch")
                    post_box(lambda hi_post: build_h_index_post(
                                 plan, hi_target, hi_post["intro"], hi_post["links"],
                                 hi_post["star"], hi_post["nostar"], hi_post["missing"]),
                             f"h_index_{hi_target}_{hi_set['end'].year}.txt", "hi_post",
                             settings=lambda: post_settings("hi", missing=True))

        # ── DIVERSITY (T16) ───────────────────────────────────────────────────
        if ch == "diversity":
            challenge_header(ch)
            # Easy = different games in the same-length period just before the start, + 3
            _dv_ap = st.session_state.get("all_plays")
            _dv_start = st.session_state.get("dv_set_start", dt.date(dt.date.today().year, 1, 1))
            _dv_end = st.session_state.get("dv_set_end", dt.date(dt.date.today().year, 12, 31))
            _dv_len = (pd.Timestamp(_dv_end) - pd.Timestamp(_dv_start)).days + 1
            _dv_prev_start = pd.Timestamp(_dv_start) - pd.Timedelta(days=_dv_len)
            _dv_prev = 0
            if _dv_ap is not None and not _dv_ap.empty:
                _dv_prev = len(diversity_games(
                    _dv_ap, _dv_prev_start, pd.Timestamp(_dv_start) - pd.Timedelta(days=1),
                    include_expansions=bool(st.session_state.get("dv_expansions", False)),
                ))
            dv_set = challenge_settings(
                "dv", show=["start", "end", "difficulty"],
                defaults={"difficulty": "Normal"}, levels=diversity_levels(_dv_prev),
                typed_levels=["Easy"],
                note="Play as many **different** games as you can in the period. Base games count once "
                "each; only plays in the period count, even if you join late. "
                "**NTM** = new to me (first-ever play in the period), **Dusty** = not played in "
                "the 3 years before the start.",
            )
            with settings_box("dv"):
                if dv_set["difficulty"] == "Easy":
                    st.caption("Easy is 'as many as you can, plus 3': type your own target. Suggestion: "
                               f"the {_dv_prev} different games you played in the previous period, + 3 = "
                               f"{_dv_prev + 3}.")
                c1, c2 = st.columns(2)
                with c1:
                    dv_restriction = st.selectbox(
                        "Count", DIV_RESTRICTIONS, key="dv_restriction",
                        help="Optional restriction: only count owned, NTM or Dusty games.",
                    )
                with c2:
                    st.markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
                    dv_exp = st.checkbox(
                        "Count expansion plays", value=False, key="dv_expansions",
                        help="Off: plays logged against an expansion are left out "
                             "(standalone expansions can't be told apart yet).",
                    )

            if load_button("Load Diversity", "btn_dv"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    _ap = st.session_state["all_plays"]
                    owned_ids = coll.loc[coll["own"].fillna(False).astype(bool), "objectid"]
                    dv_all = diversity_games(
                        _ap, dv_set["start"], dv_set["end"], owned_ids, include_expansions=dv_exp
                    )
                    dv = diversity_filter(dv_all, dv_restriction)
                    names_dv = coll.drop_duplicates("objectid").set_index("objectid")["name"]
                    dv = dv.assign(name=dv["objectid"].map(names_dv).fillna(dv["game_name"]))
                    target = int(dv_set["target"] or 1)

                    metric_cards([
                        ("Different games", f"{len(dv)}/{target}"),
                        ("NTM", int(dv["ntm"].sum())),
                        ("Dusty", int(dv["dusty"].sum())),
                        ("Owned", int(dv["owned"].sum())),
                    ])
                    st.caption(
                        f"Period: {dv_set['start']} → {dv_set['end']} · counting: {dv_restriction}"
                        + ("" if dv_exp else " · expansion plays left out")
                    )
                    if len(dv) >= target:
                        done_line(f"{dv_set['difficulty']} target reached: {len(dv)} different games.")
                    else:
                        st.info(f"{target - len(dv)} more different game(s) to reach {target}.")
                    if dv_set["difficulty"] == "Obsessed":
                        nd = int((dv["ntm"] | dv["dusty"]).sum())
                        st.markdown(
                            f"Obsessed also needs **100 new or dusty games**: you have **{nd}**"
                            + (" (done)." if nd >= 100 else f" ({100 - nd} to go).")
                        )

                    cum = cumulative_distinct(dv)
                    if not cum.empty:
                        fig_dv = go.Figure()
                        fig_dv.add_scatter(
                            x=cum["date"], y=cum["distinct"], mode="lines", line_shape="hv",
                            line=dict(color=THEME["accent"]), name="Different games",
                        )
                        fig_dv.add_hline(y=target, line=dict(color=THEME["need"], dash="dash"),
                                         annotation_text=f"Target {target}")
                        fig_dv.update_layout(
                            template=THEME["plotly_tmpl"], paper_bgcolor=THEME["plot_paper"],
                            plot_bgcolor=THEME["plot_bg"], font_color=THEME["plot_font"], **CHART_TEXT, height=320,
                            margin=dict(t=30, b=40), showlegend=False,
                            title="Different games so far", yaxis_title="Different games",
                        )
                        _chart_axes(fig_dv)
                        st.plotly_chart(fig_dv, width="stretch")

                    st.markdown(f"##### Games ({len(dv)})")
                    tags = dv.apply(
                        lambda r: " ".join(t for t, on in (("NTM", r.ntm), ("Dusty", r.dusty),
                                                           ("Owned", r.owned)) if on), axis=1,
                    ) if not dv.empty else pd.Series(dtype=str)
                    show = dv.assign(
                        bgg_url=bgg_url(dv["objectid"]) if not dv.empty else pd.Series(dtype=str),
                        first=dv["first_play"].dt.strftime("%Y/%m/%d") if not dv.empty else pd.Series(dtype=str),
                        tags=tags,
                    )[["bgg_url", "name", "first", "plays", "tags"]]
                    show.columns = ["BGG", "Game", "First play in period", "Plays", "Tags"]
                    st.dataframe(show, width="stretch", hide_index=True,
                                 column_config={"BGG": LINK_COL})
                    post_box(lambda dv_post: build_diversity_post(
                                 dv, target, dv_post["intro"], dv_post["links"], dv_post["star"], dv_post["nostar"]),
                             f"diversity_{dv_set['start'].year}.txt", "dv_post",
                             settings=lambda: post_settings("dv"))

        # ── MAGIC NUMBER (T17) ────────────────────────────────────────────────
        if ch == "magic":
            challenge_header(ch)
            owned_mn = coll[coll["own"].fillna(False).astype(bool)].drop_duplicates("objectid")
            mn_set = challenge_settings(
                "mn", show=["start", "end", "exclusions"],
                labels={"end": "Count plays up to"}, games=owned_mn,
                note="Your Magic Number is how many games you **own but have never played**. "
                "The goal is to reach 0 at some point in the year, cut it by a checkpoint, "
                "or play every game on a priority list. Expansions are left out.",
            )
            with settings_box("mn"):
                c1, c2 = st.columns(2)
                with c1:
                    mn_cp = st.selectbox(
                        "Checkpoint", [MN_ZERO, *MN_CHECKPOINTS, MN_FIXED], key="mn_checkpoint",
                    )
                mn_fixed = None
                if mn_cp == MN_FIXED:
                    with c2:
                        mn_fixed = int(st.number_input("Cut it by (games)", min_value=1, value=10, step=1,
                                                       key="mn_fixed"))
                _mn_names = owned_mn.set_index("objectid")["name"].to_dict()
                mn_priority = st.multiselect(
                    "Priority list (optional): games you'll play this year",
                    sorted(_mn_names, key=lambda i: str(_mn_names[i]).lower()),
                    format_func=lambda i: _mn_names.get(i, str(i)), key="mn_priority",
                    placeholder="Pick owned games you mean to play",
                )

            if load_button("Load Magic Number", "btn_mn"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    _ap = st.session_state["all_plays"]
                    pool = apply_exclusions(owned_mn, mn_set["exclusions"])
                    mn = magic_number(pool["objectid"], _ap, mn_set["start"], mn_set["end"])
                    cp = magic_checkpoint(len(mn["at_start"]), len(mn["now"]), mn_cp, mn_fixed)

                    metric_cards([
                        ("Magic Number now", len(mn["now"])),
                        ("New games in the period", len(mn["played_since"])),
                        ("Reduction", "—" if cp["reduction_pct"] is None else f"{cp['reduction_pct']:.0f}%"),
                        ("Checkpoint", f"≤ {cp['target']}"),
                    ])
                    st.caption(
                        f"Magic Number at the start: {len(mn['at_start'])} (owned games with no play before "
                        f"{mn_set['start']}); now = no play up to {mn_set['end']}. New games in the period = "
                        f"owned games played for the first time. All use your collection as it is today."
                    )
                    if cp["done"]:
                        done_line(f"{mn_cp}: done ({len(mn['now'])} ≤ {cp['target']}).")
                    else:
                        st.info(f"{mn_cp}: play {cp['to_go']} more unplayed game(s) to get to {cp['target']}.")

                    if mn_priority:
                        _in_p = counts_in_period(_ap, mn_set["start"], mn_set["end"])
                        pr = pd.DataFrame({"objectid": mn_priority})
                        pr["name"] = pr["objectid"].map(_mn_names)
                        pr["plays"] = map_counts(pr["objectid"], _in_p)
                        done_n = int((pr["plays"] > 0).sum())
                        st.markdown(f"##### Priority list: {done_n}/{len(pr)} played")
                        show = pr.assign(bgg_url=bgg_url(pr["objectid"]),
                                         status=pr["plays"].map(lambda n: "Played" if n else "Not yet"))[
                            ["status", "bgg_url", "name", "plays"]]
                        show.columns = ["", "BGG", "Game", "Plays in period"]
                        st.dataframe(show, width="stretch", hide_index=True,
                                     column_config={"BGG": LINK_COL})

                    st.markdown(f"##### Still unplayed ({len(mn['now'])})")
                    if mn["now"]:
                        un = pool.set_index("objectid").loc[mn["now"]].reset_index()
                        un["bgg_url"] = bgg_url(un["objectid"])
                        un["year"] = un["year"] if "year" in un else ""
                        show = un.sort_values("name")[["bgg_url", "name", "year"]]
                        show.columns = ["BGG", "Game", "Year"]
                        st.dataframe(show, width="stretch", hide_index=True,
                                     column_config={"BGG": LINK_COL})
                    else:
                        st.caption("None: every owned game has been played.")

                    if mn["played_since"]:
                        st.markdown(f"##### New games in the period ({len(mn['played_since'])})")
                        ps = pool.set_index("objectid").loc[mn["played_since"]].reset_index()
                        ps["bgg_url"] = bgg_url(ps["objectid"])
                        show = ps.sort_values("name")[["bgg_url", "name"]]
                        show.columns = ["BGG", "Game"]
                        st.dataframe(show, width="stretch", hide_index=True,
                                     column_config={"BGG": LINK_COL})
                    post_box(lambda mn_post: build_magic_number_post(
                        mn, cp["target"], _mn_names, first_play_dates(_ap, mn_set["start"], mn_set["end"]),
                        mn_post["intro"], mn_post["links"], mn_post["star"], mn_post["nostar"]),
                        f"magic_number_{mn_set['start'].year}.txt", "mn_post",
                        settings=lambda: post_settings("mn"))

        # ── DEEP DIVE (T18) ───────────────────────────────────────────────────
        if ch == "deepdive":
            challenge_header(ch)
            dd_set = challenge_settings(
                "dd", show=["start", "end", "scope", "exclusions"],
                defaults={"scope": SCOPE_PLAYED}, games=coll,
                note="Get games to high **lifetime** play counts: **Quarter** = 25, **Century** = 100, "
                "**Millennium** = 1000. A milestone counts in the period it's first reached, even if "
                "most plays came earlier. **Zero to Hero** = reaching 100 plays in the same period "
                "as the game's first-ever play (it's also a Quarter and a Century).",
            )
            with settings_box("dd"):
                c1, c2 = st.columns(2)
                with c1:
                    dd_level = st.selectbox(
                        "Level", list(DEEP_DIVE_LEVELS) + [DD_CUSTOM], index=1, key="dd_level",
                        help="Easy 3 Q + 1 C · Normal 5 Q + 2 C · Hard 10 Q + 3 C (one Zero to Hero) · "
                             "Ultimate 15 Q + 5 C (one Zero to Hero) + 1 M.",
                    )
                with c2:
                    st.markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
                    dd_every = st.checkbox(
                        "Count every 25 / 100 plays", value=False, key="dd_every",
                        help="Custom option: 50, 75, … each count as another Quarter, "
                             "and 200, 300, … as another Century.",
                    )
                dd_custom = None
                if dd_level == DD_CUSTOM:
                    cc = st.columns(4)
                    dd_custom = tuple(
                        int(col.number_input(lbl, min_value=0, value=v, step=1, key=f"dd_custom_{k}"))
                        for col, (k, lbl, v) in zip(cc, [("q", "Quarters", 5), ("c", "Centuries", 2),
                                                         ("m", "Millennia", 0), ("z", "Zero to Heroes", 0)])
                    )

            if load_button("Load Deep Dive", "btn_dd"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    _ap = st.session_state["all_plays"]
                    pool = apply_exclusions(
                        games_in_scope(coll, _ap, dd_set["scope"]), dd_set["exclusions"]
                    ).drop_duplicates("objectid")
                    names_dd = pool.set_index("objectid")["name"]
                    dd = deep_dive(_ap, pool["objectid"], dd_set["start"], dd_set["end"], every=dd_every)
                    dd["name"] = dd["objectid"].map(names_dd)
                    tot = deep_dive_totals(dd)
                    goal = deep_dive_goal(dd_level, tot, dd_custom)
                    nd = goal["need"]

                    def _vs(k):
                        return f"{tot[k]}/{nd[k]}" if nd[k] else str(tot[k])

                    metric_cards([
                        ("Quarters", _vs("quarters")), ("Centuries", _vs("centuries")),
                        ("Millennia", _vs("millennia")), ("Zero to Hero", _vs("zero_to_hero")),
                        ("Score", tot["score"]),
                    ])
                    st.caption(
                        f"Period: {dd_set['start']} → {dd_set['end']}. Score: 1 per Quarter, "
                        "5 per Century, 50 per Millennium."
                    )
                    if goal["done"]:
                        done_line(f"{dd_level} level complete!")
                    else:
                        left = [f"{v} {k.replace('_', ' ')}" for k, v in goal["left"].items() if v]
                        st.info(f"{dd_level}: still needed {', '.join(left)}.")

                    hit = dd[(dd["quarters"] + dd["centuries"] + dd["millennia"]) > 0].copy()
                    st.markdown(f"##### Milestones reached in the period ({len(hit)} games)")
                    if hit.empty:
                        st.caption("No milestone reached in this period yet.")
                    else:
                        def _got(r):
                            parts = []
                            for k, lbl in (("quarters", "Q"), ("centuries", "C"), ("millennia", "M")):
                                if r[k]:
                                    parts.append(f"{r[k]}×{lbl}" if r[k] > 1 else lbl)
                            if r["zero_to_hero"]:
                                parts.append("Zero to Hero")
                            return " + ".join(parts)
                        hit["got"] = hit.apply(_got, axis=1)
                        hit["bgg_url"] = bgg_url(hit["objectid"])
                        show = hit.sort_values(["score", "plays_at_end"], ascending=False)[
                            ["bgg_url", "name", "plays_before", "plays_at_end", "got", "next_milestone", "to_go"]]
                        show.columns = ["BGG", "Game", "Plays at start", "Plays now", "Milestones",
                                        "Next milestone", "Plays to go"]
                        st.dataframe(show, width="stretch", hide_index=True,
                                     column_config={"BGG": LINK_COL})

                    close = dd[dd["next_milestone"].notna() & (dd["plays_at_end"] > 0)].sort_values(
                        ["to_go", "plays_at_end"], ascending=[True, False]).head(15)
                    st.markdown("##### Closest to their next milestone")
                    if close.empty:
                        st.caption("No played game is short of a milestone.")
                    else:
                        show = close.assign(bgg_url=bgg_url(close["objectid"]))[
                            ["bgg_url", "name", "plays_at_end", "next_milestone", "to_go"]]
                        show.columns = ["BGG", "Game", "Plays now", "Next milestone", "Plays to go"]
                        st.dataframe(show, width="stretch", hide_index=True,
                                     column_config={"BGG": LINK_COL})
                    post_box(lambda dd_post: build_deep_dive_post(
                                 dd, nd, dd_post["intro"], dd_post["links"], dd_post["star"], dd_post["nostar"]),
                             f"deep_dive_{dd_set['start'].year}.txt", "dd_post",
                             settings=lambda: post_settings("dd"))

        # ── EXPANSIONS (T19) ──────────────────────────────────────────────────
        if ch == "expansions":
            challenge_header(ch)
            ex_set = challenge_settings(
                "ex", show=["start", "end", "exclusions", "play_count"], games=coll,
                note="Get your owned expansions to the table: play the **base games that have at least "
                "one expansion you own** during the period. The first load asks BGG which base game "
                "each expansion belongs to (cached for an hour).",
            )
            with settings_box("ex"):
                ex_require = st.checkbox(
                    "Only count a logged play of the expansion itself", value=False, key="ex_require",
                    help="Off: a play of the base game covers it. On: at least one of its owned "
                         "expansions needs its own logged play in the period.",
                )
                c1, c2 = st.columns(2)
                with c1:
                    ex_level = st.selectbox(
                        "Level (expansions played)", list(EXPANSION_LEVELS) + ["Custom"], index=2,
                        format_func=lambda l: f"{l} ({EXPANSION_LEVELS[l]})" if l in EXPANSION_LEVELS else l,
                        key="ex_level",
                    )
                with c2:
                    ex_target = (st.number_input("Custom target", min_value=1, value=50, step=1, key="ex_target")
                                 if ex_level == "Custom" else EXPANSION_LEVELS[ex_level])

            if load_button("Load Expansions", "btn_ex"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                _exp = st.session_state.get("expansions", pd.DataFrame())
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                elif _exp is None or _exp.empty or not _exp["own"].fillna(False).astype(bool).any():
                    st.info("No owned expansions in your BGG collection.")
                else:
                    _ap = st.session_state["all_plays"]
                    owned_exp = _exp[_exp["own"].fillna(False).astype(bool)][["objectid", "name"]]
                    try:
                        with st.spinner(f"Asking BGG for the base games of {len(owned_exp)} expansions…"):
                            links = fetch_expansion_bases(tuple(sorted(owned_exp["objectid"].astype(int))))
                    except BGGError as e:
                        st.error(f"Couldn't load the expansions' base games: {e}")
                        links = None
                    if links is not None:
                        names_ex = coll.drop_duplicates("objectid").set_index("objectid")["name"]

                        def _ex_rows(unused):
                            out = expansions_challenge(
                                owned_exp, links, _ap, ex_set["start"], ex_set["end"],
                                require_expansion_play=ex_require, unused_bases=unused,
                            )
                            out = apply_exclusions(out.rename(columns={"base_id": "objectid"}), ex_set["exclusions"])
                            out = filter_by_play_count(
                                out, counts_at(_ap), ex_set["min_plays"], ex_set["max_plays"],
                                ex_set["include_unplayed"],
                            )
                            out["name"] = out["objectid"].map(names_ex).fillna(out["base_name"])
                            return out

                        # "Expansion used" per played base game (default ticked); kept across reruns
                        ex_unused = set(st.session_state.get("ex_unused_bases", set()))
                        ex = _ex_rows(ex_unused)
                        ex_top = st.container()
                        if not ex_require:
                            _pl = ex[ex["base_plays"] > 0].sort_values("name", key=lambda c: c.str.lower())
                            st.markdown(f"##### Base games played in the period ({len(_pl)})")
                            st.caption("Untick **Expansion used** when you played the base game without its "
                                       "expansions: then only the expansions' own logged plays count for it.")
                            if not _pl.empty:
                                _ed = st.data_editor(
                                    pd.DataFrame({
                                        "objectid": _pl["objectid"].astype(int).values,
                                        "Base game": _pl["name"].values,
                                        "Base plays in period": _pl["base_plays"].astype(int).values,
                                        "Owned expansions": _pl["expansions"].values,
                                        "Expansion used": ~_pl["objectid"].astype(int).isin(ex_unused).values,
                                    }),
                                    disabled=["objectid", "Base game", "Base plays in period", "Owned expansions"],
                                    column_config={"objectid": None}, hide_index=True, width="stretch",
                                    key=f"ex_used_{ex_set['start']}_{ex_set['end']}_{hash(tuple(_pl['objectid']))}",
                                )
                                _new = (ex_unused - set(_ed["objectid"].astype(int))) | set(
                                    _ed.loc[~_ed["Expansion used"].astype(bool), "objectid"].astype(int))
                                if _new != ex_unused:
                                    ex_unused = _new
                                    st.session_state["ex_unused_bases"] = ex_unused
                                    ex = _ex_rows(ex_unused)
                        # distinct owned expansions (one can belong to several base games)
                        _exp_in_p = counts_in_period(_ap, ex_set["start"], ex_set["end"])
                        _linked = set(links["expansion_id"])
                        n_exp_total = len(_linked & set(owned_exp["objectid"]))
                        n_exp_played = sum(1 for i in _linked if int(_exp_in_p.get(i, 0)) > 0)
                        no_base = sorted(set(owned_exp["objectid"]) - set(links["expansion_id"]))

                        # T46: expansions that count for the level, and the BGG post
                        ex_counted = expansions_played(
                            owned_exp, links, _ap, ex_set["start"], ex_set["end"], require_expansion_play=ex_require,
                            unused_bases=() if ex_require else ex_unused,
                        )
                        ex_n = int(ex_counted["counted"].sum())
                        with ex_top:  # drawn above the "Expansion used" table
                            metric_cards([
                                ("Base games with owned expansions", len(ex)),
                                ("Covered", f"{int(ex['covered'].sum())}/{len(ex)}"),
                                ("Expansions played", f"{n_exp_played}/{n_exp_total}"),
                            ])
                            st.caption(
                                f"Period: {ex_set['start']} → {ex_set['end']}. "
                                + ("Covered = one of its owned expansions has its own logged play."
                                   if ex_require else "Covered = the base game was played with its expansions "
                                                      "(Expansion used ticked), or an expansion has its own play.")
                                + " BGG's play history does include expansion plays, logged under the expansion."
                            )
                            if no_base:
                                st.caption(f"{len(no_base)} owned expansion(s) have no base game on BGG and are left out.")
                            st.markdown(
                                f"**Level {ex_level}:** {ex_n} / {int(ex_target)} owned expansions played"
                                + (" (reached)" if ex_n >= int(ex_target) else "")
                                + (" (an expansion counts when it or its base game was played with it)."
                                   if not ex_require else " (an expansion counts when it has its own logged play).")
                            )

                        def _table(df):
                            show = df.assign(bgg_url=bgg_url(df["objectid"]),
                                             status=df["covered"].map(lambda c: "Covered" if c else "Not yet"))[
                                ["status", "bgg_url", "name", "expansions", "base_plays", "expansions_played"]]
                            show.columns = ["", "BGG", "Base game", "Owned expansions",
                                            "Base plays in period", "Expansions played"]
                            st.dataframe(show, width="stretch", hide_index=True,
                                         column_config={"BGG": LINK_COL})

                        st.markdown("##### All base games")
                        if ex.empty:
                            st.caption("No base games left after the filters.")
                        else:
                            _table(ex)
                        todo = ex[~ex["covered"]]
                        st.markdown(f"##### Not played yet ({len(todo)})")
                        if todo.empty:
                            st.caption("Every base game is covered.")
                        else:
                            _table(todo)
                        post_box(
                            lambda ex_intro: build_expansions_post(ex_counted, ex_level, ex_intro,
                                                                   target=int(ex_target)),
                            f"expansions_{ex_set['start'].year}.txt", "ex_post",
                            settings=lambda: post_intro("ex"),
                        )

        # ── FAMILIES / CATEGORIES / MECHANICS (T22) ───────────────────────────
        if ch == "fcm":
            challenge_header(ch)
            fcm_set = challenge_settings(
                "fcm", show=["start", "end", "scope", "difficulty", "exclusions"],
                defaults={"scope": SCOPE_OWNED}, levels=FCM_LEVELS,
                labels={"difficulty": "Level (games placed)"}, games=coll,
                note="Three BGG geeklists with the same rules: play games from as many **families**, "
                "**categories** or **mechanics** as you can this year. Each game counts for one "
                "item only, and up to 3 games count per item. The level is the number of games "
                "placed. Games are placed so that as many as possible count (a maximum matching); "
                "among those placements, a game goes to the item with the fewest owned games.",
            )
            with settings_box("fcm"):
                fcm_kind = st.radio("Type", list(FCM_KINDS), index=2, horizontal=True, key="fcm_kind")
                c1, c2 = st.columns(2)
                with c1:
                    fcm_per = st.number_input(
                        "Games per item you're aiming for", min_value=1, max_value=FCM_CAP, value=1, step=1,
                        key="fcm_per", help="An item is filled when it has this many games placed (the cap is 3).",
                    )
                with c2:
                    fcm_meta = st.checkbox(
                        "Leave out listing families", value=False, key="fcm_meta",
                        disabled=fcm_kind != "Family",
                        help="Families about how the game is listed rather than the game: "
                             + ", ".join(FCM_META_FAMILIES) + " (e.g. \"Digital Implementations: Board Game Arena\").",
                    )
            if load_button("Load Families / Categories / Mechanics", "btn_fcm"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    _ap = st.session_state["all_plays"]
                    fcm_scope = apply_exclusions(
                        games_in_scope(coll, _ap, fcm_set["scope"], need_details=True),
                        fcm_set["exclusions"],
                    )
                    try:
                        fcm_links = scope_links(fcm_scope, FCM_KINDS[fcm_kind])
                        if fcm_kind == "Family" and fcm_meta:
                            fcm_links = drop_meta_families(fcm_links)
                    except BGGError as e:
                        st.error(f"Couldn't load game details from BGG: {e}")
                        fcm_links = {}
                    fcm_items = fcm_challenge(
                        fcm_scope, fcm_links, _ap, fcm_set["start"], fcm_set["end"], cap=FCM_CAP
                    )
                    fcm_sum = fcm_summary(fcm_items, int(fcm_per))
                    fcm_target = int(fcm_set["target"] or 0)
                    _word = {"Family": "families", "Category": "categories", "Mechanic": "mechanics"}[fcm_kind]
                    metric_cards([
                        ("Games placed", f"{fcm_sum['placed']} / {fcm_target}"),
                        (f"{_word.capitalize()} filled ({int(fcm_per)}+ games)",
                         f"{fcm_sum['filled']} / {fcm_sum['items']}"),
                        ("Games played in scope", fcm_sum["played"]),
                    ])
                    if fcm_target and fcm_sum["placed"] >= fcm_target:
                        done_line(f"{fcm_set['difficulty']} level reached: {fcm_sum['placed']} games placed.")
                    elif fcm_target:
                        st.caption(f"{fcm_target - fcm_sum['placed']} more games to place for "
                                   f"{fcm_set['difficulty']}.")
                    if fcm_items.empty:
                        st.info(f"No {_word} found for the games in this scope.")
                    else:
                        def _names(x, n=6):
                            return ", ".join(x[:n]) + (f" … (+{len(x) - n})" if len(x) > n else "") or "—"
                        _ids_names = fcm_scope.drop_duplicates("objectid").set_index("objectid")["name"].astype(str)
                        fcm_tbl = pd.DataFrame({
                            fcm_kind: fcm_items["item"],
                            "Placed": fcm_items["n_placed"].astype(int),
                            "Games placed": fcm_items["placed_names"].map(_names),
                            "Other games played": [
                                _names([_ids_names[g] for g in pl if g not in set(pc)])
                                for pl, pc in zip(fcm_items["played"], fcm_items["placed"])
                            ],
                            "Unplayed options": fcm_items["n_options"].astype(int),
                            "Owned games": fcm_items["n_owned"].astype(int),
                            "Options in scope": fcm_items["option_names"].map(_names),
                        })
                        st.markdown(f"##### {_word.capitalize()} with games placed")
                        st.dataframe(fcm_tbl[fcm_tbl["Placed"] > 0], width="stretch", hide_index=True)
                        st.markdown(f"##### No games placed yet ({int((fcm_tbl['Placed'] == 0).sum())})")
                        st.caption("Games you played here (if any) are already placed in another item. "
                                   "Options = games in scope with this item that you haven't played in the period.")
                        st.dataframe(
                            fcm_tbl[fcm_tbl["Placed"] == 0].sort_values("Unplayed options", ascending=False),
                            width="stretch", hide_index=True,
                        )
                        fcm_g = fcm_games(fcm_items, fcm_links, _ids_names.to_dict())
                        st.markdown(f"##### Played games ({len(fcm_g)})")
                        st.caption(f"Where each game was placed and its other {_word} (fewest owned games "
                                   f"first). When a game fits several, it goes to the one with the fewest "
                                   f"owned games (hardest to fill), as long as no other game loses its place.")
                        st.dataframe(pd.DataFrame({
                            "Game": fcm_g["name"],
                            "Placed in": fcm_g["placed_in"].replace("", "— (not placed)"),
                            f"Other possible {_word}": fcm_g["other_items"].map(lambda x: ", ".join(x) or "—"),
                        }), width="stretch", hide_index=True)
                        post_box(lambda fcm_post: build_fcm_post(
                                     fcm_items, int(fcm_per), fcm_target, fcm_post["intro"],
                                     fcm_post["links"], fcm_post["star"], fcm_post["nostar"]),
                                 f"{_word}_{fcm_set['start'].year}.txt", "fcm_post",
                                 settings=lambda: post_settings("fcm"))

        # ── THROUGH THE YEARS (T24) ────────────────────────────────────────────
        if ch == "tty":
            challenge_header(ch)
            tty_set = challenge_settings(
                "tty", show=["start", "end", "scope", "exclusions"],
                defaults={"scope": SCOPE_PLAYED}, games=coll,
                note="Play a game published in **every year** from a start year up to now. Expansions "
                "count with their own year. A game counts with the year BGG lists for it (e.g. Ra: "
                "1999). Played games you don't own count too.",
            )
            with settings_box("tty"):
                c1, c2, c3 = st.columns(3)
                with c1:
                    tty_first = st.number_input("First year", min_value=1800, max_value=dt.date.today().year + 1,
                                                value=1995, step=1, key="tty_first")
                with c2:
                    follow_default("tty_last", tty_set["end"].year)
                    tty_last = st.number_input("Last year", min_value=1800, max_value=dt.date.today().year + 5,
                                               step=1, key="tty_last")
                with c3:
                    st.markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
                    tty_exp = st.checkbox("Count expansion plays", value=True, key="tty_exp")
            if load_button("Load Through the Years", "btn_tty"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                elif tty_last < tty_first:
                    st.warning("The last year is before the first year.")
                else:
                    _ap = st.session_state["all_plays"]
                    tty_scope = apply_exclusions(
                        games_in_scope(coll, _ap, tty_set["scope"], need_details=True), tty_set["exclusions"]
                    )
                    _owned_ids = coll.loc[coll["own"].fillna(False).astype(bool), "objectid"]
                    tty = through_the_years(
                        tty_scope, _ap, int(tty_first), int(tty_last), tty_set["start"], tty_set["end"],
                        owned_ids=_owned_ids, include_expansions=tty_exp,
                    )
                    n_cov = int(tty["covered"].sum())
                    metric_cards([
                        ("Years covered", f"{n_cov} / {len(tty)}"),
                        ("Years missing", len(tty) - n_cov),
                        ("Games played", int(tty["played"].map(len).sum())),
                    ])
                    if n_cov == len(tty):
                        done_line(f"Every year from {int(tty_first)} to {int(tty_last)} is covered.")
                    # One row of squares per decade
                    _rows = []
                    for dec in range((int(tty_first) // 10) * 10, int(tty_last) + 1, 10):
                        yrs = tty[(tty["year"] >= dec) & (tty["year"] < dec + 10)]
                        _rows.append((f"{dec}s: {int(yrs['covered'].sum())}/{len(yrs)}",
                                      int(yrs["covered"].sum()), len(yrs)))
                    st.caption("Years covered per decade")
                    square_rows(_rows)
                    tty_tbl = pd.DataFrame({
                        "Year": tty["year"].astype(int),
                        "Covered": tty["covered"].map({True: "Yes", False: "No"}),
                        "Games played": tty["played_names"].map(lambda x: ", ".join(x) or "—"),
                        "Owned candidates": tty["candidate_names"].map(
                            lambda x: ", ".join(x[:6]) + (f" … (+{len(x) - 6})" if len(x) > 6 else "") or "—"
                        ),
                    })
                    st.dataframe(tty_tbl, width="stretch", hide_index=True)
                    missing = tty_tbl[tty_tbl["Covered"] == "No"]
                    st.markdown(f"##### Missing years ({len(missing)})")
                    if missing.empty:
                        st.caption("None.")
                    else:
                        st.dataframe(missing[["Year", "Owned candidates"]], width="stretch", hide_index=True)
                    post_box(lambda tty_intro: build_through_the_years_post(tty, tty_intro),
                             f"through_the_years_{tty_set['start'].year}.txt", "tty_post",
                             settings=lambda: post_intro("tty"))

        # ── OLD BUT GOOD (T25) ─────────────────────────────────────────────────
        if ch == "obg":
            challenge_header(ch)
            obg_set = challenge_settings(
                "obg", show=["start", "end", "scope", "difficulty", "exclusions"],
                defaults={"scope": SCOPE_PLAYED, "difficulty": "Normal"},
                levels=OLD_BUT_GOOD_LEVELS, games=coll,
                note="Pick a cutoff year and play **different games published before it** during the "
                "period. Digital plays count. Played games you don't own count too.",
            )
            with settings_box("obg"):
                obg_cut = st.number_input(
                    "Cutoff year (games published before it count)", min_value=1800,
                    max_value=dt.date.today().year + 1, value=2000, step=1, key="obg_cut",
                )
            if load_button("Load Old but Good", "btn_obg"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    _ap = st.session_state["all_plays"]
                    obg_scope = apply_exclusions(
                        games_in_scope(coll, _ap, obg_set["scope"], need_details=True), obg_set["exclusions"]
                    )
                    _owned_ids = coll.loc[coll["own"].fillna(False).astype(bool), "objectid"]
                    obg = old_but_good(obg_scope, _ap, int(obg_cut), obg_set["start"], obg_set["end"],
                                       owned_ids=_owned_ids)
                    obg_target = int(obg_set["target"] or 0)
                    n_obg = len(obg["played"])
                    metric_cards([
                        (f"Games before {int(obg_cut)} played", f"{n_obg} / {obg_target}"),
                        ("Still to play", max(0, obg_target - n_obg)),
                        ("Owned old games not played", len(obg["unplayed_owned"])),
                    ])
                    if obg_target and n_obg >= obg_target:
                        done_line(f"{obg_set['difficulty']} level reached: {n_obg} games.")
                    st.markdown("##### Played in the period")
                    if obg["played"].empty:
                        st.caption("No games published before the cutoff played yet.")
                    else:
                        _pl = obg["played"].assign(bgg_url=lambda d: bgg_url(d["objectid"]))
                        _pl = _pl[["bgg_url", "name", "year", "first_play", "plays"]].assign(
                            first_play=lambda d: pd.to_datetime(d["first_play"]).dt.strftime("%Y/%m/%d"))
                        _pl.columns = ["BGG", "Game", "Year", "First play", "Plays in period"]
                        st.dataframe(_pl, width="stretch", hide_index=True, column_config={"BGG": LINK_COL})
                    st.markdown(f"##### Owned old games not played yet ({len(obg['unplayed_owned'])})")
                    if not obg["unplayed_owned"].empty:
                        _un = obg["unplayed_owned"].assign(bgg_url=lambda d: bgg_url(d["objectid"]))
                        _un = _un[["bgg_url", "name", "year"]]
                        _un.columns = ["BGG", "Game", "Year"]
                        st.dataframe(_un, width="stretch", hide_index=True, column_config={"BGG": LINK_COL})
                    post_box(lambda obg_post: build_old_but_good_post(
                                 obg, obg_target, obg_post["intro"], obg_post["links"],
                                 obg_post["star"], obg_post["nostar"]),
                             f"old_but_good_{obg_set['start'].year}.txt", "obg_post",
                             settings=lambda: post_settings("obg"))

        # ── FAVORITE DESIGNER (T23) ───────────────────────────────────────────
        if ch == "fdz":
            challenge_header(ch)
            fdz_set = challenge_settings(
                "fdz", show=["start", "end", "scope", "exclusions"],
                defaults={"scope": SCOPE_PLAYED}, games=coll,
                note="Choose favorite designers and play several **different games** by each in the "
                "period (online, offline and solo all count). Either x games from each designer, "
                "or all the games you own by them. Click **Load designers** first: it reads the "
                "designers of the games in your scope from BGG.",
            )
            with settings_box("fdz"):
                c1, c2 = st.columns(2)
                with c1:
                    fdz_level = st.selectbox("Level", list(DESIGNER_LEVELS), index=1, key="fdz_level")
                with c2:
                    fdz_mode = st.radio("Goal", [FDZ_EACH, FDZ_ALL], horizontal=True, key="fdz_mode")
                _need_each, _need_all = DESIGNER_LEVELS[fdz_level]
                if fdz_mode == FDZ_ALL and _need_all is None:
                    st.caption(f"{fdz_level} has no 'all owned games' option; it needs "
                               f"{_need_each} designer(s) with x games each.")
                else:
                    _n = _need_all if fdz_mode == FDZ_ALL else _need_each
                    st.caption(f"{fdz_level}: {_n} designer(s)"
                               + (" with all their owned games played." if fdz_mode == FDZ_ALL else " with x games each."))

            if load_button("Load designers", "btn_fdz"):
                _problem = plays_problem(
                    st.session_state.get("all_plays"), st.session_state.get("plays_error")
                )
                if _problem:
                    getattr(st, _problem[0])(_problem[1])
                else:
                    _ap = st.session_state["all_plays"]
                    _scope = apply_exclusions(
                        games_in_scope(coll, _ap, fdz_set["scope"], need_details=True), fdz_set["exclusions"]
                    )
                    try:
                        fdz_links = scope_links(_scope, "designers")
                    except BGGError as e:
                        st.error(f"Couldn't load game details from BGG: {e}")
                        fdz_links = None
                    if fdz_links is not None:
                        _owned_ids = coll.loc[coll["own"].fillna(False).astype(bool), "objectid"]
                        fdz_opts = designer_options(_scope, fdz_links, _ap,
                                                    fdz_set["start"], fdz_set["end"], owned_ids=_owned_ids)
                        if fdz_opts.empty:
                            st.info("No designers found for the games in this scope.")
                        else:
                            _label = {r.designer: f"{r.designer} ({r.played} played, {r.owned} owned)"
                                      for r in fdz_opts.itertuples()}
                            _default_n = (_need_all if fdz_mode == FDZ_ALL and _need_all else _need_each) or 1
                            follow_default("fdz_pick", list(fdz_opts["designer"][:_default_n]),
                                           options=list(fdz_opts["designer"]))
                            fdz_pick = st.multiselect(
                                "Your designers", list(fdz_opts["designer"]), format_func=lambda d: _label[d],
                                placeholder="Pick designers, e.g. Reiner Knizia",
                                key="fdz_pick", help="Sorted by different games played in the period, then owned.",
                            )
                            fdz_targets = {}
                            if fdz_mode == FDZ_EACH and fdz_pick:
                                fdz_x = st.number_input("x games each", min_value=1, value=5, step=1, key="fdz_x")
                                _ed = st.data_editor(
                                    pd.DataFrame({"Designer": fdz_pick, "Games": [int(fdz_x)] * len(fdz_pick)}),
                                    disabled=["Designer"], hide_index=True, key=f"fdz_targets_{int(fdz_x)}",
                                    column_config={"Games": st.column_config.NumberColumn(min_value=1, step=1)},
                                )
                                fdz_targets = dict(zip(_ed["Designer"], _ed["Games"].fillna(int(fdz_x)).astype(int)))
                                st.caption("Change a designer's number for a bonus game, e.g. 5x5 + 1.")
                            fdz_prog = designer_progress(
                                fdz_pick, fdz_targets, _scope, fdz_links, _ap,
                                fdz_set["start"], fdz_set["end"], owned_ids=_owned_ids, mode=fdz_mode,
                            )
                            fdz_sum = designer_summary(fdz_prog, fdz_level, fdz_mode)
                            if fdz_prog.empty:
                                st.info("Pick at least one designer to see your progress and the BGG post.")
                            else:
                                metric_cards([
                                    ("Games counted", f"{fdz_sum['counted']} / {fdz_sum['needed']}"),
                                    ("Designers done", f"{fdz_sum['designers_done']} / {len(fdz_prog)}"),
                                    (f"Designers {fdz_level} needs", fdz_sum["level_need"] or "—"),
                                ])
                                if fdz_sum["level_done"]:
                                    done_line(f"{fdz_level} level reached.")
                                square_rows([
                                    (f"{r.designer}: {len(r.played)}/{r.target}{' (done)' if r.done else ''}",
                                     min(len(r.played), r.target), r.target)
                                    for r in fdz_prog.itertuples()
                                ])
                                st.markdown("")
                                fdz_tbl = pd.DataFrame({
                                    "Designer": fdz_prog["designer"],
                                    "Played": [f"{len(p)}/{t}" for p, t in zip(fdz_prog["played"], fdz_prog["target"])],
                                    "Games played": fdz_prog["played_names"].map(lambda x: ", ".join(x) or "—"),
                                    "Owned, not played yet": fdz_prog["candidate_names"].map(lambda x: ", ".join(x) or "—"),
                                })
                                st.dataframe(fdz_tbl, width="stretch", hide_index=True)
                                post_box(lambda fdz_intro: build_designer_post(fdz_prog, fdz_intro),
                                         f"favorite_designer_{fdz_set['start'].year}.txt", "fdz_post",
                                         settings=lambda: post_intro("fdz"))
    guild_footer()
