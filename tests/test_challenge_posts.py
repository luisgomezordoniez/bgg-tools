"""BGG post builders for the Part 2 challenges (NxN, Staircase, H-Index, …) and
their shared helpers. Rows are symbols + TAB + extra info + TAB + game name."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bgg_logic import (  # noqa: E402
    badge, badge_strip, stars, game_ref, post_row, post_lines, post_text, STAR, NOSTAR,
)


def test_badge_accepts_microbadges_and_emoji_codes():
    assert badge(39148) == "[microbadge=39148]"
    assert badge("39148") == "[microbadge=39148]"
    assert badge(":star:") == ":star:"
    assert badge_strip([(":star:", 2), (5, 1)], length=4, fill=":nostar:") == (
        ":star: :star: [microbadge=5] :nostar:")


def test_stars_with_custom_symbols():
    assert stars(2, 3) == f"{STAR} {STAR} {NOSTAR}"
    assert stars(5, 3) == f"{STAR} {STAR} {STAR}"
    assert stars(1, 2, star=111, nostar=":x:") == "[microbadge=111] :x:"


def test_rows_names_and_header():
    assert game_ref(13, "Catan") == "Catan"
    assert game_ref(13, "Catan", links=True) == "[thing=13][/thing]"
    assert post_row(":star:", "Catan", 7) == ":star:\t7\tCatan"
    assert post_row(":star:", "Catan") == ":star:\tCatan"
    assert post_lines("", 3, 10) == ["[b]Progress: 3/10[/b]", ""]
    assert post_lines(" Hi ", 3, 10) == ["Hi", "", "[b]Progress: 3/10[/b]", ""]
    assert post_text(["a", "", ""]) == "a\n"


# ── NxN ───────────────────────────────────────────────────────────────────────
from bgg_logic import nxn_progress, build_nxn_post  # noqa: E402


def plays_of(rows):
    df = pd.DataFrame([(d, g) for d, g, k in rows for _ in range(k)], columns=["date", "objectid"])
    df["date"] = pd.to_datetime(df["date"])
    return df


def test_nxn_post():
    plays = plays_of([("2026-01-02", 1, 3), ("2026-02-01", 2, 1), ("2025-05-01", 2, 4)])
    prog = nxn_progress(plays, [1, 2, 3], "2026-01-01", "2026-12-31", n=3)
    prog["name"] = prog["objectid"].map({1: "Azul", 2: "Brass", 3: "Catan"})
    assert build_nxn_post(prog, 3) == (
        "[b]Progress: 4/9[/b]\n\n"
        ":star: :star: :star:\t3\tAzul\n"
        ":star: :nostar: :nostar:\t1\tBrass\n"
        ":nostar: :nostar: :nostar:\n"
    )
    linked = build_nxn_post(prog, 3, intro="My 3x3", links=True, star=1, nostar=2)
    assert linked.startswith("My 3x3\n\n[b]Progress: 4/9[/b]\n\n")
    assert "[microbadge=1] [microbadge=1] [microbadge=1]\t3\t[thing=1][/thing]" in linked


# ── Staircase ─────────────────────────────────────────────────────────────────
from bgg_logic import (  # noqa: E402
    staircase_progress, build_staircase_post, lifetime_staircase, build_lifetime_staircase_post,
)

NAMES = {1: "Azul", 2: "Brass", 3: "Catan", 4: "Dune"}


def test_staircase_post():
    plays = plays_of([("2026-01-02", 1, 3), ("2026-02-01", 2, 1)])
    prog = staircase_progress(plays, [1, 2], "2026-01-01", "2026-12-31", n=3)
    prog["name"] = prog["objectid"].map(NAMES)
    assert build_staircase_post(prog, 3) == (
        "[b]Progress: 4/6[/b]\n\n"
        ":star: :star: :star:\tstep 3\tAzul\n"
        ":star: :nostar:\tstep 2\tBrass\n"
        ":nostar:\tstep 1\n"
    )


def test_lifetime_staircase_rows_and_higher_top():
    counts = pd.Series({1: 5, 2: 3, 3: 3, 4: 1})
    rows = lifetime_staircase(counts)
    assert rows["step"].tolist() == [5, 4, 3, 2, 1]
    assert rows["objectid"].tolist()[:4] == [1, 2, 3, 4] and pd.isna(rows["objectid"].iloc[4])
    assert rows["filled"].tolist() == [True, False, True, False, False]
    assert rows["needed"].tolist() == [0, 1, 0, 1, 1]
    higher = lifetime_staircase(counts, top=6)  # aim higher: Azul's 5 is short of step 6
    assert higher["step"].iloc[0] == 6 and higher["needed"].iloc[0] == 1 and len(higher) == 6


def test_lifetime_staircase_post():
    rows = lifetime_staircase(pd.Series({1: 3, 2: 1}))
    rows["name"] = rows["objectid"].map(NAMES)
    assert build_lifetime_staircase_post(rows) == (
        "[b]Progress: 1/3 steps[/b]\n\n"
        ":star:\tstep 3 (3 plays)\tAzul\n"
        ":nostar:\tstep 2 (1 plays, 1 to go)\t[i]Brass[/i]\n"
        ":nostar:\tstep 1\n"
    )


# ── H-Index ───────────────────────────────────────────────────────────────────
from bgg_logic import h_index_plan, build_h_index_post  # noqa: E402


def test_h_index_post():
    plan = h_index_plan(pd.Series({1: 5, 2: 2, 3: 0, 4: 3}), 3)
    plan["name"] = plan["objectid"].map(NAMES)
    # below h first, fewest missing plays first; then the games already at h
    assert build_h_index_post(plan, 3) == (
        "[b]Progress: 2/3[/b]\n\n"
        ":nostar:\tBrass\t1 to go\n"
        ":star:\tAzul\n"
        ":star:\tDune\n"
    )
    assert build_h_index_post(plan, 3, missing_badge="39147", star="39148", nostar=":x:") == (
        "[b]Progress: 2/3[/b]\n\n"
        ":x:\tBrass\t[microbadge=39147] 1\n"
        "[microbadge=39148]\tAzul\n"
        "[microbadge=39148]\tDune\n"
    )


def test_h_index_post_sorts_by_missing_plays():
    plan = h_index_plan(pd.Series({1: 0, 2: 3, 3: 1}), 4)
    plan["name"] = plan["objectid"].map(NAMES)
    post = build_h_index_post(plan, 4, links=True)
    assert post == (
        "[b]Progress: 0/4[/b]\n\n"
        ":nostar:\t[thing=2][/thing]\t1 to go\n"
        ":nostar:\t[thing=3][/thing]\t3 to go\n"
        ":nostar:\t[thing=1][/thing]\t4 to go\n"
        ":nostar:\t(new game)\t4 to go\n"
    )


def test_h_index_post_short_plan():
    short = h_index_plan(pd.Series({1: 5}), 2)
    short["name"] = "Azul"
    assert build_h_index_post(short, 2) == "[b]Progress: 1/2[/b]\n\n:nostar:\t(new game)\t2 to go\n:star:\tAzul\n"


# ── Diversity ─────────────────────────────────────────────────────────────────
from bgg_logic import diversity_games, build_diversity_post  # noqa: E402


def test_diversity_post_tags_and_slots():
    plays = plays_of([("2020-01-01", 2, 1), ("2025-06-01", 3, 1),
                      ("2026-01-05", 1, 1), ("2026-02-01", 2, 2), ("2026-03-01", 3, 1)])
    g = diversity_games(plays, "2026-01-01", "2026-12-31")
    g["name"] = g["objectid"].map(NAMES)
    assert build_diversity_post(g, 15, per_row=10) == (
        "[b]Progress: 3/15[/b]\n\n"
        ":star:\tNTM\tAzul\n"
        ":star:\tDusty\tBrass\n"
        ":star:\tCatan\n"
        "\n[b]Slots left (12)[/b]\n"
        + " ".join([":nostar:"] * 10) + "\n"
        ":nostar: :nostar:\n"
    )
    assert "Slots left" not in build_diversity_post(g, 3)


# ── Magic Number ──────────────────────────────────────────────────────────────
from bgg_logic import magic_number, magic_checkpoint, first_play_dates, build_magic_number_post  # noqa: E402


def test_magic_number_post():
    plays = plays_of([("2025-01-01", 1, 1), ("2026-03-02", 2, 1), ("2026-01-20", 3, 2)])
    mn = magic_number([1, 2, 3, 4], plays, "2026-01-01", None)  # start: 2, 3, 4 unplayed
    cp = magic_checkpoint(len(mn["at_start"]), len(mn["now"]), "Reach 0")
    post = build_magic_number_post(mn, cp["target"], NAMES, first_play_dates(plays, "2026-01-01", "2026-12-31"))
    assert post == (
        "[b]Progress: 2/3[/b]\n"
        "Magic Number: 3 → 1 (checkpoint ≤ 0)\n\n"
        ":star:\tJan 20\tCatan\n"
        ":star:\tMar 02\tBrass\n"
        ":nostar:\tDune\n"
    )
    # past the checkpoint: the real count (3 needed, 2 played since the start → checkpoint ≤ 2 needs 1)
    assert build_magic_number_post(mn, 2, NAMES).startswith("[b]Progress: 2/1[/b]")


# ── Old but Good ──────────────────────────────────────────────────────────────
from bgg_logic import old_but_good, build_old_but_good_post  # noqa: E402


def test_old_but_good_post():
    games = pd.DataFrame({"objectid": [1, 2, 3], "name": ["Azul", "Brass", "Catan"], "year": [2017, 1999, 1995]})
    plays = plays_of([("2026-03-01", 2, 1), ("2026-02-01", 3, 2), ("2026-01-01", 1, 1)])
    obg = old_but_good(games, plays, 2000, "2026-01-01", "2026-12-31")
    assert build_old_but_good_post(obg, 4) == (
        "[b]Progress: 2/4[/b]\n\n"
        ":star:\t1995\tCatan\n"
        ":star:\t1999\tBrass\n"
        ":nostar:\n:nostar:\n"
    )
    assert build_old_but_good_post(obg, 1).startswith("[b]Progress: 2/1[/b]")  # real count, past the target


# ── Families / Categories / Mechanics ─────────────────────────────────────────
from bgg_logic import fcm_challenge, build_fcm_post  # noqa: E402


def test_fcm_post_sections_slots_and_candidates():
    scope = pd.DataFrame({"objectid": [1, 2, 3, 4], "name": ["Azul", "Brass", "Catan", "Dune"], "own": True})
    links = {1: ("Tiles",), 2: ("Tiles", "Trains"), 3: ("Dice",), 4: ("Dice",)}
    plays = plays_of([("2026-01-02", 1, 1), ("2026-02-01", 2, 1)])
    items = fcm_challenge(scope, links, plays, "2026-01-01", "2026-12-31")
    post = build_fcm_post(items, 2, 25)
    assert post.startswith("[b]Progress: 2/25[/b]\n\n")
    sections = post.split("\n\n")[1:]
    assert sections[0] in ("[b]Tiles[/b]\n:star:\tAzul\n:nostar:", "[b]Tiles[/b]\n:star:\tAzul\n:star:\tBrass")
    assert "[b]Dice[/b]\n:nostar:\t[i]Catan, Dune[/i]\n:nostar:" in post
    assert build_fcm_post(items, 1, 25, links=True).count("[thing=") >= 3


# ── Played Each Year ──────────────────────────────────────────────────────────
from bgg_logic import play_streaks, build_played_each_year_post  # noqa: E402


def test_played_each_year_post_grouped_by_streak():
    plays = plays_of([(f"{y}-05-01", 1, 1) for y in (2021, 2022, 2023, 2024, 2025)]
                     + [(f"{y}-05-01", 2, 1) for y in (2022, 2023, 2024, 2025)]
                     + [(f"{y}-05-01", 3, 1) for y in (2022, 2023, 2024, 2025)]
                     + [(f"{y}-05-01", 4, 1) for y in (2024, 2025)]
                     + [("2026-02-01", 1, 1), ("2026-02-01", 3, 1)])
    st = play_streaks(plays, 2025)
    this_year = set(plays.loc[plays["date"].dt.year == 2026, "objectid"])
    assert build_played_each_year_post(st, this_year, NAMES, 2026, min_streak=4) == (
        "[b]Progress: 2/3[/b]\n\n"
        "[b]5 years (2021–2025)[/b]\n:star:\tAzul\n\n"
        "[b]4 years (2022–2025)[/b]\n:nostar:\tBrass\n:star:\tCatan\n"
    )
    # "at least M games with a streak of N years"; Dune's 2-year streak is out at N = 4
    post = build_played_each_year_post(st, this_year, NAMES, 2026, min_streak=4, at_least=5)
    assert post.startswith("[b]Progress: 2/5[/b]") and "Dune" not in post
    # past the target: the real count
    assert build_played_each_year_post(st, this_year, NAMES, 2026, min_streak=4, at_least=1).startswith(
        "[b]Progress: 2/1[/b]")
