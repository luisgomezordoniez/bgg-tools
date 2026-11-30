"""T26 Centuries / Decades / Millennia and the T51 posts."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import (  # noqa: E402
    BAND_CENTURIES, BAND_DECADES, BAND_MILLENNIA, band_label, build_centuries_post,
    centuries_progress, centuries_summary, rank_bands,
)

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "examples")


def example(name):
    """An example post without its "Comment for claude" paragraph and the
    hand-added champion geeklist link at the end."""
    text = open(os.path.join(EXAMPLES, name), encoding="utf-8").read()
    text = text.split("\n\n", 1)[1]
    lines = [ln for ln in text.rstrip("\n").split("\n") if not ln.startswith("[listitem=")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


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
    assert band_label(0, 100, post=True) == "(1,100]"
    assert band_label(100, 200, post=True) == "(100,200]"
    assert band_label(1000, 2000, post=True, kind=BAND_MILLENNIA) == "(1000, 2000]"
    assert band_label(10000, None, post=True, kind=BAND_MILLENNIA) == "(10000, )"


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


def test_post_lists_empty_bands_with_nostar():
    prog = centuries_progress(GAMES, plays([("2026-01-05", 1)]), rank_bands(BAND_CENTURIES, 300))
    assert build_centuries_post(prog) == (
        "[b]Progress: 1/3[/b]\n\n"
        ":star:\t(1,100]\t[thing=1][/thing]\n"
        ":nostar:\t(100,200]\n"
        ":nostar:\t(200,300]\n"
    )


def _example_games(rows):
    """Games and plays that reproduce an example: one rank per listed thing."""
    games, ps = [], []
    for k, (lo, ids) in enumerate(rows):
        for j, gid in enumerate(ids):
            games.append((gid, f"G{gid}", lo + 1 + j))
            ps.append((f"2026-01-{1 + j:02d}", gid))
    return pd.DataFrame(games, columns=["objectid", "name", "rank"]), plays(ps)


def test_centuries_post_matches_example():
    ex = example("centuries_2026.txt")
    rows = []
    for ln in ex.split("\n"):
        if ln.startswith(":star:"):
            _, label, thing = ln.split("\t")
            hi = int(label.strip("(]").split(",")[1])
            rows.append((hi - 100, [int(thing[7:-9])]))
    games, p = _example_games(rows)
    prog = centuries_progress(games, p, rank_bands(BAND_CENTURIES, 3000), "2026-01-01", "2026-12-31")
    ours = build_centuries_post(prog, intro="I'll use the rankings as Jan 1st.")
    # Known differences from the hand-written example: it says "competed" and
    # "31/31" with 30 bands listed (see the open questions).
    ex = ex.replace("Challenge competed", "Challenge completed").replace("31/31", "30/30")
    assert ours == ex


def test_archaeologist_post_matches_example():
    ex = example("archeology_2026.txt")
    rows = []
    for ln in ex.split("\n"):
        if ln.startswith(":star:"):
            lo = int(ln.split("(")[1].split(",")[0])
            ids = [int(t.split("]")[0]) for t in ln.split("[thing=")[1:]]
            rows.append((lo, ids))
    games, p = _example_games(rows)
    prog = centuries_progress(games, p, rank_bands(BAND_MILLENNIA), "2026-01-01", "2026-12-31", per_band=2)
    intro = ex.split("\n\n")[0]
    ours = build_centuries_post(prog, BAND_MILLENNIA, per_band=2, intro=intro)
    # The example's last band has a space instead of a TAB before the games.
    assert ours == ex.replace("(10000, ) [thing", "(10000, )\t[thing")
