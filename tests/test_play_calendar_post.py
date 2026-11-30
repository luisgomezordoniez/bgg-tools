"""Play Calendar: missing days and the BGG post."""
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import build_play_calendar_post, play_calendar_days, play_calendar_goal  # noqa: E402

EXAMPLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "docs", "examples", "play_calendar_2026.txt")


def plays(dates):
    df = pd.DataFrame({"date": pd.to_datetime(list(dates))})
    df["objectid"] = 1
    return df


def test_days_status_and_goal():
    p = plays(["2020-01-17"] * 2 + ["2026-01-17"] + ["2019-03-03"] + ["2026-05-05"] * 2 + ["2021-07-07"] * 3)
    d = play_calendar_days(p, "2026-01-01", "2026-12-31").set_index("label")
    assert len(d) == 365  # jul-07 already had 3 plays before 2026
    assert d.loc["jan-17", "status"] == "done" and d.loc["jan-17", "total"] == 3
    assert d.loc["mar-03", "status"] == "previous"
    assert d.loc["may-05", "status"] == "open" and d.loc["may-05", "in_period"] == 2
    assert d.loc["feb-29", "total"] == 0 and d.loc["feb-29", "status"] == "open"
    assert play_calendar_goal(49) == 25 and play_calendar_goal(0) == 0


def test_days_empty():
    d = play_calendar_days(plays([]), "2026-01-01", "2026-12-31")
    assert len(d) == 366 and not d["done"].any()
    assert build_play_calendar_post(d.iloc[0:0], goal=0) == "Progress: 0/0\n"


def _canonical(line):
    """An example row with its stars written the same way: the hand-made post mixes
    ⭐, :nostar: and the 39149 badge for empty slots, and spaces for TABs."""
    m = re.match(r"(\[microbadge=\d+\])\s+([a-z]{3}-\d\d)\s*(.*)$", line)
    badge, label, rest = m.groups()
    n = rest.count(":star:") + rest.count("⭐")
    if badge == "[microbadge=39148]":
        n = 3  # a done date has 3 plays (two rows show only 2 stars)
    return badge, label, n


def test_post_matches_example():
    raw = open(EXAMPLE, encoding="utf-8").read().strip("\n").split("\n")
    lines = raw[1:]  # drop the "Comment for claude" line
    while lines[0] == "":
        lines.pop(0)
    rows = [_canonical(ln) for ln in lines if ln.startswith("[microbadge=")]
    # Every other date already had 3 plays before 2026
    listed = {lbl for _, lbl, _ in rows}
    dates = []
    for d in pd.date_range("2024-01-01", "2024-12-31"):
        lbl = d.strftime("%b-%d").lower()
        if lbl not in listed:
            dates += [d.replace(year=2020)] * 3
    for badge, lbl, n in rows:
        day = pd.Timestamp(f"2024-{lbl}")
        # 2026 has no Feb 29, so its plays are from 2024: "played in a previous year" (39144),
        # where the hand-made post shows 39149
        year = 2020 if badge == "[microbadge=39144]" else (2024 if lbl == "feb-29" else 2026)
        dates += [day.replace(year=year)] * n
    days = play_calendar_days(plays(dates), "2026-01-01", "2026-12-31")
    intro = lines[0]
    ours = build_play_calendar_post(days, target=3, goal=play_calendar_goal(len(days), 0.5), intro=intro)
    expected = []
    for ln in lines:
        if ln.startswith("[microbadge="):
            badge, lbl, n = _canonical(ln)
            badge = "[microbadge=39144]" if lbl == "feb-29" else badge
            ln = f"{badge}\t{lbl}\t" + " ".join([":star:"] * n + [":nostar:"] * (3 - n))
        expected.append(ln)
    assert ours == "\n".join(expected) + "\n"
