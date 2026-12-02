"""BGG post builders for the Part 2 challenges (NxN, Staircase, H-Index, …) and
their shared helpers. Rows are symbols + TAB + extra info + TAB + game name."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bgg_logic import (  # noqa: E402
    badge, badge_strip, stars, game_ref, post_row, post_lines, post_text, STAR, NOSTAR,
)


def test_badge_accepts_microbadges_and_emoji_codes():
    assert badge(39148) == "[microbadge=39148]"
    assert badge("39148") == "[microbadge=39148]"
    assert badge(":star:") == ":star:"
    assert badge_strip([(":star:", 2), (5, 1)], length=4, fill=":nostar:") == (
        ":star: :star: [microbadge=5] :nostar:")


def test_stars_with_custom_symbols():
    assert stars(2, 3) == f"{STAR} {STAR} {NOSTAR}"
    assert stars(5, 3) == f"{STAR} {STAR} {STAR}"
    assert stars(1, 2, star=111, nostar=":x:") == "[microbadge=111] :x:"


def test_rows_names_and_header():
    assert game_ref(13, "Catan") == "Catan"
    assert game_ref(13, "Catan", links=True) == "[thing=13][/thing]"
    assert post_row(":star:", "Catan", 7) == ":star:\t7\tCatan"
    assert post_row(":star:", "Catan") == ":star:\tCatan"
    assert post_lines("", 3, 10) == ["[b]Progress: 3/10[/b]", ""]
    assert post_lines(" Hi ", 3, 10) == ["Hi", "", "[b]Progress: 3/10[/b]", ""]
    assert post_text(["a", "", ""]) == "a\n"
