"""T46 Expansions BGG post."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bgg_logic import build_expansions_post, expansions_played  # noqa: E402
EXAMPLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "docs", "examples", "expansions_2025.txt")


def plays(rows):
    df = pd.DataFrame(rows, columns=["date", "objectid"])
    df["date"] = pd.to_datetime(df["date"])
    return df


OWNED = pd.DataFrame({"objectid": [10, 11, 12, 13], "name": ["Zeta Exp", "Alpha Exp", "Beta Exp", "No Base"]})
LINKS = pd.DataFrame({"expansion_id": [10, 11, 12], "base_id": [1, 1, 2]})
P = plays([("2025-03-01", 1), ("2025-02-01", 12), ("2024-05-01", 2), ("2025-04-01", 13)])


def test_expansions_played_base_play_counts():
    e = expansions_played(OWNED, LINKS, P, "2025-01-01", "2025-12-31")
    assert list(e["objectid"]) == [12, 11, 10, 13]  # Beta Feb (own play), Alpha/Zeta Mar (base), No Base Apr
    assert e["counted"].all()


def test_expansions_played_require_own_play():
    e = expansions_played(OWNED, LINKS, P, "2025-01-01", "2025-12-31", require_expansion_play=True)
    assert list(e[e["counted"]]["objectid"]) == [12, 13]
    assert list(e[~e["counted"]]["name"]) == ["Alpha Exp", "Zeta Exp"]


def test_expansions_played_empty():
    assert expansions_played(OWNED.iloc[0:0], LINKS, P).empty
    e = expansions_played(OWNED, None, plays([]))
    assert not e["counted"].any() and list(e["name"]) == ["Alpha Exp", "Beta Exp", "No Base", "Zeta Exp"]


def test_post_matches_example():
    raw = open(EXAMPLE, encoding="utf-8").read().strip("\n").split("\n")
    # drop the "Comment for claude" line and the hand-added champion entry link
    lines = [ln for ln in raw[1:] if not ln.startswith("Challenge champion entry")]
    while lines[-1] == "":
        lines.pop()
    ex = "\n".join(lines) + "\n"
    intro = lines[0]
    done_ids = [int(ln.split("[thing=")[1].split("]")[0]) for ln in lines if ln[:1].isdigit()]
    cand = [ln.split(":nostar:  ")[1] for ln in lines if ln.startswith(":nostar:")]
    owned = pd.DataFrame({"objectid": done_ids + list(range(1, len(cand) + 1)),
                          "name": [f"E{i}" for i in done_ids] + cand})
    p = plays([(pd.Timestamp("2025-01-01") + pd.Timedelta(days=i), g) for i, g in enumerate(done_ids)])
    e = expansions_played(owned, None, p, "2025-01-01", "2025-12-31", require_expansion_play=True)
    # the example's candidates are in the owner's own order; ours are by name
    e = pd.concat([e[e["counted"]], e[~e["counted"]].set_index("name").loc[cand].reset_index()])
    ours = build_expansions_post(e, "Hard", intro=intro)
    # Hand-made differences: a missing space in row 6, "Candiates", no blank line before it.
    fixed = (ex.replace("6. :star:[thing", "6. :star: [thing")
               .replace("[b]Candiates:[/b]", "[b]Candidates:[/b]"))
    assert ours == fixed


def test_post_in_progress_and_no_candidates():
    e = expansions_played(OWNED, LINKS, P, "2025-01-01", "2025-12-31")
    text = build_expansions_post(e, "Easy")
    assert text.startswith("[b]Progress: 4/12[/b]\n\n1. :star: [thing=12][/thing]\n")
    assert "Complete!" not in text and "Candidates" not in text
    assert "[b]Complete![/b]" in build_expansions_post(e, "Custom", target=4)


def test_expansions_played_unused_base():
    # base 1 played without its expansions: Alpha / Zeta don't count; Beta has its own play
    e = expansions_played(OWNED, LINKS, P, "2025-01-01", "2025-12-31", unused_bases={1})
    assert list(e[e["counted"]]["objectid"]) == [12, 13]
    e = expansions_played(OWNED, LINKS, P, "2025-01-01", "2025-12-31", unused_bases=())
    assert e["counted"].all()
