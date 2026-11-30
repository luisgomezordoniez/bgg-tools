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


EXAMPLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "docs", "examples", "designers_2026.txt")


def test_designer_post_matches_example():
    from bgg_logic import build_designer_post
    raw = open(EXAMPLE, encoding="utf-8").read().strip("\n").split("\n")
    lines = [ln for ln in raw if not ln.startswith(("Comment for claude", "[listitem="))]
    while lines[0] == "":
        lines.pop(0)
    while lines[-1] == "":
        lines.pop()
    ex = "\n".join(lines) + "\n"
    rows = [ln for ln in lines if ":star:" in ln]
    scope, links, ps, designers, targets = [], {}, [], [], {}
    day = 0
    for ln in rows:
        name = ln.split("[b]")[1].split("[/b]")[0]
        ids = [int(t.split("]")[0]) for t in ln.split("[thing=")[1:]]
        designers.append(name)
        targets[name] = ln.count(":star:")
        for g in ids:
            scope.append((g, f"G{g}"))
            links[g] = (name,)
            day += 1
            ps.append((pd.Timestamp("2026-01-01") + pd.Timedelta(days=day), g))
    prog = designer_progress(designers, targets, pd.DataFrame(scope, columns=["objectid", "name"]), links,
                             plays(ps), "2026-01-01", "2026-12-31")
    ours = build_designer_post(prog, intro="I'll do a 5x5 +1 challenge of")
    # Hand-made differences: the progress count (6 + 4 × 5 = 26 played), and the
    # leading space / missing colon on the later designer lines.
    fixed = ex.replace("Progress: 25/26", "Progress: 26/26").replace("\n :star:", "\n:star:")
    for d in designers[1:]:
        fixed = fixed.replace(f"[b]{d}[/b] [thing", f"[b]{d}[/b]: [thing")
    assert ours == fixed


def test_designer_post_in_progress_with_candidates():
    from bgg_logic import build_designer_post
    prog = designer_progress(["Reiner Knizia"], {"Reiner Knizia": 3}, SCOPE, LINKS, P,
                             "2026-01-01", "2026-12-31", owned_ids=[1, 2])
    assert build_designer_post(prog) == (
        "[b]Progress: 2/3[/b]\n\n"
        ":star: :star: :nostar: [b]Reiner Knizia[/b]: [thing=1][/thing], [thing=4][/thing]\n\n"
        "[b]Candidates[/b]\n"
        ":nostar: [b]Reiner Knizia[/b]: Tigris\n"
    )
    assert build_designer_post(prog.iloc[0:0]) == "[b]Progress: 0/0[/b]\n"
