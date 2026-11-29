import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import nxn_progress, nxn_summary  # noqa: E402


def make(rows):
    out = []
    for date, gid, n in rows:
        out += [(date, gid, f"G{gid}", False)] * n
    df = pd.DataFrame(out, columns=["date", "objectid", "game_name", "incomplete"])
    df["date"] = pd.to_datetime(df["date"])
    return df


START, END = "2026-01-01", "2026-12-31"


def test_auto_picks_most_played_in_period_and_caps_at_n():
    plays = make([("2026-02-01", 1, 5), ("2026-02-01", 2, 2), ("2026-02-01", 3, 4), ("2025-01-01", 4, 9)])
    p = nxn_progress(plays, [1, 2, 3, 4], START, END, n=3)
    # game 4's plays are all before the start, so the top 3 are 1, 3, 2
    assert list(p["objectid"]) == [1, 3, 2]


def test_auto_top_n_with_ties_uses_objectid():
    plays = make([("2026-02-01", 5, 2), ("2026-02-01", 2, 2), ("2026-02-01", 9, 2)])
    p = nxn_progress(plays, [9, 5, 2], START, END, n=2)
    assert list(p["objectid"]) == [2, 5]


def test_counted_is_capped_at_n():
    plays = make([("2026-02-01", 1, 15)])
    p = nxn_progress(plays, [1], START, END, n=10)
    r = p.iloc[0]
    assert (r.plays, r.counted, r.to_go, r.done) == (15, 10, 0, True)


def test_declared_keeps_unplayed_and_order():
    plays = make([("2026-02-01", 1, 3)])
    p = nxn_progress(plays, [], START, END, n=3, declared=[7, 1, 7, 8, 9])
    assert list(p["objectid"]) == [7, 1, 8]  # duplicates dropped, cut to N
    assert list(p["plays"]) == [0, 3, 0]


def test_plays_on_start_and_end_dates_count():
    plays = make([("2025-12-31", 1, 1), ("2026-01-01", 1, 1), ("2026-12-31", 1, 1), ("2027-01-01", 1, 1)])
    assert nxn_progress(plays, [1], START, END, n=10).iloc[0].plays == 2


def test_summary_counts_missing_games_as_to_go():
    plays = make([("2026-02-01", 1, 10), ("2026-02-01", 2, 4)])
    s = nxn_summary(nxn_progress(plays, [1, 2], START, END, n=10), 10)
    assert s == {"games_done": 1, "games_picked": 2, "counted": 14, "total": 100,
                 "to_go": 86, "pct": 14.0, "complete": False}


def test_zero_plays():
    p = nxn_progress(make([]), [1, 2], START, END, n=10)
    assert p.empty
    s = nxn_summary(p, 10)
    assert s["counted"] == 0 and s["to_go"] == 100


def test_complete():
    plays = make([("2026-02-01", g, 2) for g in (1, 2)])
    s = nxn_summary(nxn_progress(plays, [1, 2], START, END, n=2), 2)
    assert s["complete"] and s["games_done"] == 2
