"""Played Each Year: consecutive-year streaks."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import play_streaks  # noqa: E402


def plays(rows):
    return pd.DataFrame({"date": pd.to_datetime([d for d, _ in rows]), "objectid": [g for _, g in rows]})


def test_play_streaks():
    p = plays([("2023-05-01", 1), ("2024-01-01", 1), ("2025-12-31", 1), ("2025-03-01", 1),
               ("2021-01-01", 2), ("2025-06-01", 2),   # gap in 2022–2024: streak 1
               ("2024-01-01", 3),                      # not played in 2025: no streak
               ("2026-01-01", 4)])                     # after the end year
    s = play_streaks(p, 2025)
    assert s.to_dict() == {1: 3, 2: 1}
    assert s.dtype == "int64"
    assert play_streaks(p, 2026).to_dict() == {4: 1}


def test_play_streaks_empty():
    assert play_streaks(None, 2025).empty
    empty = play_streaks(plays([]), 2025)
    assert empty.empty and empty.dtype == "int64"
