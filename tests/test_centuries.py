"""T26 Centuries / Decades / Millennia (Archaeologist)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import (  # noqa: E402
    BAND_CENTURIES, BAND_DECADES, BAND_MILLENNIA, band_label,
    centuries_progress, centuries_summary, rank_bands,
)

def plays(rows):
    df = pd.DataFrame(rows, columns=["date", "objectid"])
    df["date"] = pd.to_datetime(df["date"])
    df["game_name"] = "x"
    return df


def test_rank_bands():
    assert len(rank_bands(BAND_CENTURIES)) == 20
    assert rank_bands(BAND_CENTURIES)[0] == (0, 100) and rank_bands(BAND_CENTURIES)[-1] == (1900, 2000)
    assert len(rank_bands(BAND_CENTURIES, 3000)) == 30
    assert rank_bands(BAND_DECADES) == [(i, i + 10) for i in range(0, 100, 10)]
    mil = rank_bands(BAND_MILLENNIA)
    assert mil[0] == (1000, 2000) and mil[-2] == (9000, 10000) and mil[-1] == (10000, None)
    assert len(mil) == 10
    assert rank_bands(BAND_MILLENNIA, open_end=False)[-1] == (9000, 10000)


def test_band_labels():
    assert band_label(0, 100) == "1–100" and band_label(10000, None) == "10,001+"


GAMES = pd.DataFrame({
    "objectid": [1, 2, 3, 4, 5, 6],
    "name": ["A", "B", "C", "D", "E", "Unranked"],
    "rank": [5, 100, 101, 150, 2500, None],
})


def test_progress_all_bands_even_empty_and_first_play_order():
    p = plays([("2026-03-01", 2), ("2026-01-05", 1), ("2025-12-31", 3), ("2026-02-01", 5)])
    prog = centuries_progress(GAMES, p, rank_bands(BAND_CENTURIES), "2026-01-01", "2026-12-31")
    assert len(prog) == 20
    top = prog.iloc[0]
    assert top["played"] == [1, 2] and top["placed"] == [1] and top["covered"]
    second = prog.iloc[1]  # C was played before the period: candidate
    assert second["played"] == [] and second["candidates"] == [3, 4] and not second["covered"]
    assert prog.iloc[19]["n_played"] == 0  # 2500 is past rank 2000
    s = centuries_summary(prog)
    assert s == {"bands": 20, "covered": 1, "placed": 1, "needed": 20, "done": False}


def test_progress_empty_inputs():
    prog = centuries_progress(GAMES.iloc[0:0], plays([]), rank_bands(BAND_DECADES))
    assert len(prog) == 10 and not prog["covered"].any()
    prog = centuries_progress(GAMES, None, rank_bands(BAND_DECADES))
    assert prog.iloc[0]["candidates"] == [1]
    assert centuries_summary(prog.iloc[0:0])["done"] is False
