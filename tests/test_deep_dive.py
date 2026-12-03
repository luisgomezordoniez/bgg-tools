import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import deep_dive, deep_dive_goal, deep_dive_totals  # noqa: E402


def make(rows):
    out = []
    for date, gid, n in rows:
        out += [(date, gid, f"G{gid}", False)] * n
    df = pd.DataFrame(out, columns=["date", "objectid", "game_name", "incomplete"])
    df["date"] = pd.to_datetime(df["date"])
    return df


START, END = "2026-01-01", "2026-12-31"


def row(d, gid):
    return d.set_index("objectid").loc[gid]


def test_quarter_reached_in_period_counts_even_if_most_plays_were_earlier():
    plays = make([("2025-01-01", 1, 24), ("2026-06-01", 1, 1)])
    r = row(deep_dive(plays, [1], START, END), 1)
    assert (r.quarters, r.centuries, r.score) == (1, 0, 1)
    assert r.date_25 == pd.Timestamp("2026-06-01")
    assert (r.next_milestone, r.to_go) == (100, 75)


def test_already_past_milestone_before_start_does_not_count():
    plays = make([("2025-01-01", 1, 30), ("2026-02-01", 1, 5)])
    r = row(deep_dive(plays, [1], START, END), 1)
    assert r.quarters == 0 and r.next_milestone == 100


def test_zero_to_hero_counts_as_quarter_and_century():
    plays = make([("2026-01-01", 1, 60), ("2026-12-31", 1, 40)])  # on both edge days
    r = row(deep_dive(plays, [1], START, END), 1)
    assert r.zero_to_hero and (r.quarters, r.centuries) == (1, 1)
    assert r.score == 6
    assert r.date_100 == pd.Timestamp("2026-12-31")


def test_not_zero_to_hero_when_played_before():
    plays = make([("2025-12-31", 1, 1), ("2026-02-01", 1, 99)])
    r = row(deep_dive(plays, [1], START, END), 1)
    assert not r.zero_to_hero and r.centuries == 1


def test_millennium():
    plays = make([("2025-01-01", 1, 990), ("2026-02-01", 1, 10)])
    r = row(deep_dive(plays, [1], START, END), 1)
    assert (r.quarters, r.centuries, r.millennia, r.score) == (0, 0, 1, 50)
    assert pd.isna(r.next_milestone)


def test_every_25_and_100_with_custom_option():
    plays = make([("2025-01-01", 1, 40), ("2026-02-01", 1, 170)])  # 40 → 210
    r = row(deep_dive(plays, [1], START, END, every=True), 1)
    # quarters: 50, 75, 100, 125, 150, 175, 200 → 7; centuries: 100, 200 → 2
    assert (r.quarters, r.centuries, r.millennia) == (7, 2, 0)
    assert (r.next_milestone, r.to_go) == (225, 15)


def test_play_after_end_date_does_not_count():
    plays = make([("2025-01-01", 1, 24), ("2027-01-01", 1, 1)])
    assert row(deep_dive(plays, [1], START, END), 1).quarters == 0


def test_zero_plays_and_totals():
    d = deep_dive(make([]), [1, 2], START, END)
    assert deep_dive_totals(d) == {"quarters": 0, "centuries": 0, "millennia": 0,
                                   "zero_to_hero": 0, "score": 0}
    assert list(d["to_go"]) == [25, 25]


@pytest.mark.parametrize("level,totals,done", [
    ("Easy", {"quarters": 3, "centuries": 1}, True),
    ("Easy", {"quarters": 2, "centuries": 1}, False),
    ("Normal", {"quarters": 5, "centuries": 2}, True),
    ("Hard", {"quarters": 10, "centuries": 3, "zero_to_hero": 0}, False),
    ("Hard", {"quarters": 10, "centuries": 3, "zero_to_hero": 1}, True),
    ("Ultimate", {"quarters": 15, "centuries": 5, "zero_to_hero": 1, "millennia": 0}, False),
    ("Ultimate", {"quarters": 15, "centuries": 5, "zero_to_hero": 1, "millennia": 1}, True),
])
def test_levels(level, totals, done):
    assert deep_dive_goal(level, totals)["done"] is done


def test_custom_level_and_left():
    g = deep_dive_goal("Custom", {"quarters": 1}, custom=(4, 0, 0, 0))
    assert not g["done"] and g["left"]["quarters"] == 3
    with pytest.raises(ValueError):
        deep_dive_goal("Mythic", {})


# ── 📋 BGG post ───────────────────────────────────────────────────────────────
from bgg_logic import build_deep_dive_post  # noqa: E402


def test_deep_dive_post_lists_milestones_and_open_slots():
    plays = make([("2025-06-01", 1, 20), ("2026-03-01", 1, 10),   # 1: Quarter on 2026-03-01
                  ("2026-02-01", 2, 30),                          # 2: Quarter on 2026-02-01
                  ("2025-01-01", 3, 99), ("2026-05-05", 3, 1)])   # 3: Century (and a Quarter before)
    dd = deep_dive(plays, [1, 2, 3], START, END)
    dd["name"] = dd["objectid"].map({1: "Alpha", 2: "Beta", 3: "Gamma"})
    need = deep_dive_goal("Normal", deep_dive_totals(dd))["need"]  # 5 Q + 2 C
    post = build_deep_dive_post(dd, need, intro="My dive")
    lines = post.splitlines()
    assert lines[:3] == ["My dive", "", "[b]Progress: 2/5 Quarters, 1/2 Centuries[/b]"]
    q = lines.index("[b]Quarters (25 plays)[/b]")
    assert lines[q + 1:q + 3] == [":star:\t2026-02-01\tBeta", ":star:\t2026-03-01\tAlpha"]
    assert lines[q + 3:q + 6] == [":nostar:"] * 3
    c = lines.index("[b]Centuries (100 plays)[/b]")
    assert lines[c + 1:c + 3] == [":star:\t2026-05-05\tGamma", ":nostar:"]
    assert "Millennia" not in post and "Zero to Hero" not in post  # not needed, not reached


def test_deep_dive_post_links_and_symbols():
    dd = deep_dive(make([("2026-02-01", 7, 25)]), [7], START, END)
    dd["name"] = "Seven"
    post = build_deep_dive_post(dd, {"quarters": 1, "centuries": 0, "millennia": 0, "zero_to_hero": 0},
                                links=True, star="39148")
    assert post.startswith("[b]Progress: 1/1 Quarters[/b]")
    assert "[microbadge=39148]\t2026-02-01\t[thing=7][/thing]" in post
