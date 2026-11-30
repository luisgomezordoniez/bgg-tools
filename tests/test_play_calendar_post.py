"""Play Calendar: missing dates and the BGG post."""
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


def test_missing_dates_and_status():
    p = plays(["2026-01-17"] * 3 + ["2019-03-03"] + ["2026-05-05"] * 2 + ["2021-07-07"])
    d = play_calendar_days(p, "2026-01-01", "2026-12-31").set_index("label")
    assert len(d) == 364  # mar-03 and jul-07 were played before 2026
    assert "mar-03" not in d.index and "jul-07" not in d.index
    assert d.loc["jan-17", "status"] == "done" and d.loc["jan-17", "in_period"] == 3
    assert d.loc["may-05", "status"] == "open" and d.loc["may-05", "in_period"] == 2
    # Feb 29 can't be played in 2026: still a missing date
    assert d.loc["feb-29", "in_period"] == 0 and d.loc["feb-29", "status"] == "open"
    assert play_calendar_goal(49) == 25 and play_calendar_goal(0) == 0


def test_target_one():
    d = play_calendar_days(plays(["2026-01-17"]), "2026-01-01", "2026-12-31", target=1).set_index("label")
    assert d.loc["jan-17", "done"] and not d.loc["jan-18", "done"]


def test_days_empty():
    d = play_calendar_days(plays([]), "2026-01-01", "2026-12-31")
    assert len(d) == 366 and not d["done"].any()
    assert build_play_calendar_post(d.iloc[0:0], goal=0) == "Progress: 0/0\n"


def _canonical(line):
    """An example row, read the same way whatever the hand-made post used: it mixes
    ⭐, :nostar: and the 39149 badge for empty slots, and spaces for TABs."""
    m = re.match(r"(\[microbadge=\d+\])\s+([a-z]{3}-\d\d)\s*(.*)$", line)
    badge, label, rest = m.groups()
    n = rest.count(":star:") + rest.count("⭐")
    if badge == "[microbadge=39148]":
        n = 3  # a completed date has 3 plays (two rows show only 2 stars)
    return badge, label, n


def test_post_matches_example():
    raw = open(EXAMPLE, encoding="utf-8").read().strip("\n").split("\n")
    lines = raw[1:]  # drop the "Comment for claude" line
    while lines[0] == "":
        lines.pop(0)
    rows = [_canonical(ln) for ln in lines if ln.startswith("[microbadge=")]
    listed = {lbl for _, lbl, _ in rows}
    dates = []
    for d in pd.date_range("2024-01-01", "2024-12-31"):  # every other date was played before 2026
        if d.strftime("%b-%d").lower() not in listed:
            dates.append(d.replace(year=2020))
    for _, lbl, n in rows:
        if lbl != "feb-29":  # no Feb 29 in 2026: its stars can't be from the period
            dates += [pd.Timestamp(f"2026-{lbl}")] * n
    days = play_calendar_days(plays(dates), "2026-01-01", "2026-12-31")
    ours = build_play_calendar_post(days, target=3, goal=play_calendar_goal(len(days), 0.5), intro=lines[0])
    expected = []
    for ln in lines:
        if ln.startswith("[microbadge="):
            badge, lbl, n = _canonical(ln)
            if lbl == "feb-29":
                n = 0
            # 39144 (late Nov / Dec rows) doesn't match the definitions: those dates
            # are not completed, so they are "still missing" (39149).
            badge = "[microbadge=39149]" if badge == "[microbadge=39144]" else badge
            ln = f"{badge}\t{lbl}\t" + " ".join([":star:"] * n + [":nostar:"] * (3 - n))
        expected.append(ln)
    assert ours == "\n".join(expected) + "\n"
