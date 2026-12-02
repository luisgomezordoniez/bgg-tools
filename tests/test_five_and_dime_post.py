import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import (  # noqa: E402
    badge_strip, build_five_and_dime_post, milestones_in_period, microbadge,
)

B, I, N, S = 54120, 54118, 54126, 54116  # before, in period, new game, slot


def make(rows):
    out = []
    for date, gid, n in rows:
        out += [(date, gid, f"G{gid}", False)] * n
    df = pd.DataFrame(out, columns=["date", "objectid", "game_name", "incomplete"])
    df["date"] = pd.to_datetime(df["date"])
    return df


NAMES = {1: "Azul", 2: "Brass", 3: "Cascadia", 4: "Dune", 5: "Everdell", 6: "Flip 7", 7: "Gizmos"}


def post(plays, ids, level="Normal", targets=(5, 10), **kw):  # period = calendar 2025
    m = milestones_in_period(plays, ids, "2025-01-01", "2025-12-31", (5, 10))
    m["name"] = m["objectid"].map(NAMES)
    return build_five_and_dime_post(m, level, targets, **kw)


def strip(*parts):
    return " ".join(microbadge(b) for b, n in parts for _ in range(n))


# ── badge_strip ───────────────────────────────────────────────────────────────
def test_badge_strip_pads_and_never_exceeds_length():
    assert badge_strip([(B, 2), (I, 1)], length=5, fill=S) == strip((B, 2), (I, 1), (S, 2))
    assert badge_strip([(B, 4), (I, 4)], length=5, fill=S) == strip((B, 4), (I, 1))
    assert badge_strip([(B, -1), (I, 2)]) == strip((I, 2))
    assert badge_strip([], length=0, fill=S) == ""


# ── full post ─────────────────────────────────────────────────────────────────
PLAYS = make([
    ("2024-05-01", 1, 3), ("2025-03-01", 1, 2),   # Azul 3 → 5: completes Fives on Mar 1
    ("2025-02-01", 2, 5),                         # Brass new → 5: completes Fives on Feb 1
    ("2024-01-01", 3, 2), ("2025-06-01", 3, 1),   # Cascadia 2 → 3: Fives candidate
    ("2024-01-01", 4, 6), ("2025-07-01", 4, 4),   # Dune 6 → 10: completes Dimes
    ("2024-01-01", 5, 7),                         # Everdell 7, nothing this year: Dimes candidate
    ("2024-01-01", 6, 12),                        # Flip 7 already at 12: in neither list
    ("2024-01-01", 7, 2),                         # Gizmos 2: Fives candidate, ties broken by name? no, by plays
])


def test_no_intro_line_by_default():
    lines = post(PLAYS, [1, 2, 3, 4, 5, 6, 7], year=2025).split("\n")
    assert lines[:3] == ["[b]Normal level in progress[/b]", "", f"{microbadge(I)}: Plays from 2025."]
    assert not any("I will aim" in l for l in lines)


def test_post_structure_and_ordering():
    text = post(PLAYS, [1, 2, 3, 4, 5, 6, 7], year=2025, intro="I will aim for the normal level.")
    lines = text.split("\n")
    assert lines[:9] == [
        "[b]Normal level in progress[/b]",
        "",
        "I will aim for the normal level.",
        "",
        f"{microbadge(I)}: Plays from 2025.",
        f"{microbadge(B)}: Plays from before 2025.",
        f"{microbadge(N)}: New game in 2025.",
        "The number next to the game name is the number of plays at the start of the year.",
        "",
    ]
    fives = lines.index("[b]Fives[/b]")
    dimes = lines.index("[b]Dimes[/b]")
    assert lines[fives + 1] == "" and lines[fives + 2] == "[b]Progress: 2/5[/b]"
    # completed in the order they reached 5: Brass (Feb) then Azul (Mar)
    assert lines[fives + 3] == f"{strip((I, 5))}\tBrass\t{microbadge(N)}"
    assert lines[fives + 4] == f"{strip((B, 3), (I, 2))}\tAzul\t3"
    assert lines[fives + 5] == ""
    # candidates: start ascending, then name (Cascadia 2, Gizmos 2)
    assert lines[fives + 6] == f"{strip((B, 2), (I, 1), (S, 2))}\tCascadia\t2"
    assert lines[fives + 7] == f"{strip((B, 2), (S, 3))}\tGizmos\t2"
    assert lines[dimes - 1] == ""
    assert lines[dimes + 2] == "[b]Progress: 1/5[/b]"
    assert lines[dimes + 3] == f"{strip((B, 6), (I, 4))}\tDune\t6"
    assert lines[dimes + 4] == ""
    assert lines[dimes + 5] == f"{strip((B, 7), (S, 3))}\tEverdell\t7"
    assert "Flip 7" not in text
    assert text.endswith("\tEverdell\t7\n")


def test_period_wording_when_not_a_calendar_year():
    text = post(PLAYS, [1])
    assert f"{microbadge(I)}: Plays in the period." in text
    assert "plays at the start of the period." in text


EXAMPLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "docs", "examples", "five_and_dime_2025.txt")


def _shape(text):
    """Line kinds, with runs of game rows collapsed: H=bold, T=text, R=rows, _=blank."""
    out = []
    for line in text.rstrip("\n").split("\n"):
        kind = ("R" if "\t" in line else "_" if not line.strip() else
                line if line.startswith("[b]") and "level" not in line and "Progress" not in line else
                "P" if line.startswith("[b]Progress") else "H" if line.startswith("[b]") else "T")
        if not (kind == "R" and out and out[-1] == "R"):
            out.append(kind)
    return out


def test_shape_matches_the_example_file():
    import pytest
    if not os.path.exists(EXAMPLE):
        pytest.skip("docs/examples/five_and_dime_2025.txt not present")
    example = open(EXAMPLE, encoding="utf-8").read()
    ours = post(PLAYS, [1, 2, 3, 4, 5, 6, 7], year=2025, intro="I will aim for the normal level.")
    ex, us = _shape(example), _shape(ours)
    # The example has one hand-added blank line after the Dimes progress line; ignore it.
    dimes_p = ex.index("[b]Dimes[/b]") + 2
    if ex[dimes_p + 1] == "_":
        del ex[dimes_p + 1]
    assert us == ex
    # the lines after the header (aim + legend) are word for word the same
    assert ours.split("\n")[1:8] == example.split("\n")[1:8]


def test_every_row_has_target_badges_and_two_tabs():
    text = post(PLAYS, [1, 2, 3, 4, 5, 6, 7])
    for line in text.split("\n"):
        if "\t" in line:
            badges, name, start = line.split("\t")
            n = badges.count("[microbadge=")
            assert n in (5, 10)


def test_new_unplayed_games_come_first_among_candidates():
    plays = make([("2024-01-01", 3, 1)])
    text = post(plays, [3, 7])  # Gizmos never played → new game, listed first
    lines = text.split("\n")
    i = lines.index("[b]Fives[/b]")
    assert lines[i + 3] == ""  # nothing completed
    assert lines[i + 4] == f"{strip((S, 5))}\tGizmos\t{microbadge(N)}"
    assert lines[i + 5].endswith("\tCascadia\t1")


def test_only_selected_targets_and_completed_header():
    plays = make([("2025-01-01", g, 5) for g in range(1, 6)])
    text = post(plays, [1, 2, 3, 4, 5], level="Easy", targets=(5,))
    assert text.startswith("[b]Easy level completed[/b]\n")
    assert "[b]Dimes[/b]" not in text and "[b]Progress: 5/5[/b]" in text


def test_plays_on_start_and_end_dates_count_in_period():
    plays = make([("2024-12-31", 1, 4), ("2025-01-01", 1, 1), ("2025-12-31", 2, 5), ("2026-01-01", 3, 5)])
    text = post(plays, [1, 2, 3], targets=(5,))
    assert f"{strip((B, 4), (I, 1))}\tAzul\t4" in text
    assert f"{strip((I, 5))}\tBrass\t{microbadge(N)}" in text
    assert f"{strip((S, 5))}\tCascadia\t{microbadge(N)}" in text  # 2026 plays are after the end


def test_custom_badges():
    text = post(make([]), [1], targets=(5,), badges={"slot": 1, "new_game": 2})
    assert f"{strip((1, 5))}\tAzul\t{microbadge(2)}" in text


def test_zero_games():
    text = post(make([]), [], targets=(5, 10))
    assert "[b]Progress: 0/5[/b]" in text


# ── one section per game (Sky Team rule) ──────────────────────────────────────
from bgg_logic import five_and_dime_sections  # noqa: E402


def sections(plays, ids, targets=(5, 10), cap=5):
    m = milestones_in_period(plays, ids, "2025-01-01", "2025-12-31", (5, 10))
    m["name"] = m["objectid"].map(lambda i: NAMES.get(i, f"G{i}"))
    sec = five_and_dime_sections(m, targets, cap)
    ids_of = lambda idx: [int(m.at[i, "objectid"]) for i in idx]  # noqa: E731
    return {t: {k: ids_of(v) for k, v in d.items()} for t, d in sec.items()}


def test_extra_fives_move_up_to_dimes_candidates():
    # 6 games go 4 → 5..9 in 2025 (cap 5): the last one to reach 5 moves to Dimes
    rows = [("2024-01-01", g, 4) for g in range(1, 7)]
    rows += [(f"2025-0{g}-01", g, 1 + (g == 6) * 4) for g in range(1, 7)]  # game 6 ends at 9
    sec = sections(make(rows), range(1, 7))
    assert sec[5]["completed"] == [1, 2, 3, 4, 5]
    assert sec[10]["candidates"] == [6]
    assert sec[10]["completed"] == []


def test_game_under_five_at_start_but_five_by_end_is_a_dimes_candidate_when_fives_full():
    # Sky Team: 4 at the start, 9 at the end; Fives already has 5 others
    rows = [("2024-01-01", g, 4) for g in range(1, 6)] + [("2025-01-0%d" % g, g, 1) for g in range(1, 6)]
    rows += [("2024-01-01", 7, 4), ("2025-06-01", 7, 5)]
    text = post(make(rows), list(range(1, 6)) + [7], year=2025)
    lines = text.split("\n")
    dimes = lines.index("[b]Dimes[/b]")
    assert f"{strip((B, 4), (I, 5), (S, 1))}\tGizmos\t4" in lines[dimes:]
    assert sum("\tGizmos\t" in line for line in lines) == 1  # listed once only


def test_under_five_to_ten_counts_once_and_prefers_dimes():
    plays = make([("2025-02-01", 1, 10)])            # 0 → 10
    sec = sections(plays, [1])
    assert sec[10]["completed"] == [1] and sec[5]["completed"] == []


def test_under_five_to_ten_moves_back_to_fives_when_dimes_has_spare():
    rows = [("2024-01-01", g, 6) for g in (11, 12)] + [("2025-03-01", g, 4) for g in (11, 12)]  # 6 → 10
    rows += [("2025-01-10", 1, 10)]                  # 0 → 10, could fill Fives
    sec = sections(make(rows), [1, 11, 12], cap=2)
    assert sec[10]["completed"] == [11, 12]
    assert sec[5]["completed"] == [1]


def test_each_game_in_one_section_only():
    rows = [("2024-01-01", g, g % 9) for g in range(1, 20)] + [("2025-05-01", g, g % 6) for g in range(1, 20)]
    sec = sections(make(rows), range(1, 20), cap=3)
    listed = [g for t in sec.values() for part in t.values() for g in part]
    assert len(listed) == len(set(listed))


def test_only_dimes_selected_includes_games_reaching_five():
    plays = make([("2024-01-01", 1, 3), ("2025-02-01", 1, 3)])  # 3 → 6
    sec = sections(plays, [1], targets=(10,))
    assert sec == {10: {"completed": [], "candidates": [1]}}
