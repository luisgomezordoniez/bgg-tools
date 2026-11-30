"""T23 Favorite Designer."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import (  # noqa: E402
    FDZ_ALL, designer_options, designer_progress, designer_summary,
)

SCOPE = pd.DataFrame({"objectid": [1, 2, 3, 4, 5], "name": ["Ra", "Tigris", "Azul", "Lost Cities", "Promo"]})
LINKS = {1: ("Reiner Knizia",), 2: ("Reiner Knizia",), 3: ("Michael Kiesling",),
         4: ("Reiner Knizia", "(Uncredited)"), 5: ()}


def plays(rows):
    df = pd.DataFrame(rows, columns=["date", "objectid"])
    df["date"] = pd.to_datetime(df["date"])
    return df


P = plays([("2026-03-01", 4), ("2026-01-02", 1), ("2025-12-01", 2), ("2026-02-02", 3), ("2026-02-03", 3)])


def test_designer_options():
    opts = designer_options(SCOPE, LINKS, P, "2026-01-01", "2026-12-31", owned_ids=[1, 2, 3])
    assert list(opts["designer"]) == ["Reiner Knizia", "Michael Kiesling"]  # (Uncredited) skipped
    assert opts.iloc[0][["played", "owned", "in_scope"]].tolist() == [2, 2, 3]


def test_designer_progress_x_each():
    prog = designer_progress(["Reiner Knizia", "Michael Kiesling", "Nobody"],
                             {"Reiner Knizia": 3, "Michael Kiesling": 1, "Nobody": 2},
                             SCOPE, LINKS, P, "2026-01-01", "2026-12-31", owned_ids=[1, 2, 3])
    rk = prog.iloc[0]
    assert rk["played"] == [1, 4] and rk["played_names"] == ["Ra", "Lost Cities"]
    assert rk["target"] == 3 and not rk["done"] and rk["candidates"] == [2]
    assert prog.iloc[1]["done"] and prog.iloc[2]["played"] == []
    s = designer_summary(prog, "Normal")
    assert s == {"counted": 3, "needed": 6, "designers_done": 1, "level_done": False, "level_need": 3}
    assert designer_summary(prog, "Easy")["level_done"]


def test_designer_progress_all_owned():
    prog = designer_progress(["Reiner Knizia"], {}, SCOPE, LINKS, P, "2026-01-01", "2026-12-31",
                             owned_ids=[1, 2], mode=FDZ_ALL)
    rk = prog.iloc[0]
    assert rk["target"] == 2 and rk["played"] == [1] and rk["candidates"] == [2] and not rk["done"]
    assert designer_summary(prog, "Hard", FDZ_ALL)["level_need"] == 1


def test_designer_empty_cases():
    assert designer_options(SCOPE.iloc[0:0], LINKS, P).empty
    assert designer_options(SCOPE, {}, P).empty
    prog = designer_progress([], {}, SCOPE, LINKS, P)
    assert prog.empty and designer_summary(prog)["counted"] == 0
    prog = designer_progress(["Reiner Knizia"], {"Reiner Knizia": 2}, SCOPE, LINKS, plays([]))
    assert prog.iloc[0]["played"] == []
