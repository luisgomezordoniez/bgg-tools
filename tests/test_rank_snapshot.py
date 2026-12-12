"""T27: Jan 1 ranking snapshot (data/ranks/YYYY-01-01.csv) and its fetch script."""
import io
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from bgg_logic import (  # noqa: E402
    apply_rank_snapshot, centuries_progress, rank_bands, read_rank_snapshot, snapshot_date,
)
import fetch_rank_snapshot  # noqa: E402

BEEFSACK = """ID,Name,Year,Rank,Average,Bayes average,Users rated,URL,Thumbnail
224517,Brass: Birmingham,2018,1,8.56,8.389,61268,/boardgame/224517/brass-birmingham,x
12,Ra,1999,150,7.7,7.5,33505,/boardgame/12/ra,x
bad,Broken,2000,3,1,1,1,/x,x
42,"Tigris, Euphrates",1997,99,7.6,7.4,1,/x,x
"""


def test_trim_and_write(tmp_path):
    rows = fetch_rank_snapshot.trim(BEEFSACK)
    assert rows == [(224517, 1), (42, 99), (12, 150)]
    path = tmp_path / "2026-01-01.csv"
    fetch_rank_snapshot.write(rows, str(path))
    assert path.read_text().splitlines() == ["ID,Rank", "224517,1", "42,99", "12,150"]
    ranks = read_rank_snapshot(str(path))
    assert ranks.to_dict() == {224517: 1, 42: 99, 12: 150} and ranks.dtype == "int64"


def test_snapshot_date():
    assert snapshot_date("2026-03-04") == "2026-01-01"
    assert snapshot_date(pd.Timestamp("2027-01-01")) == "2027-01-01"


def test_apply_rank_snapshot():
    games = pd.DataFrame({"objectid": [12, 42, 7], "name": ["Ra", "T&E", "X"],
                          "rank": pd.array([113, 120, 900], dtype="Int64")})
    ranks = read_rank_snapshot(io.StringIO("ID,Rank\n12,150\n42,99\n"))
    out = apply_rank_snapshot(games, ranks)
    assert out["rank"].tolist()[:2] == [150, 99] and pd.isna(out["rank"].iloc[2])
    assert games["rank"].tolist() == [113, 120, 900]  # input untouched
    assert apply_rank_snapshot(games, None) is games
    assert apply_rank_snapshot(games.iloc[0:0], ranks).empty
    empty = read_rank_snapshot(io.StringIO("ID,Rank\n"))
    assert apply_rank_snapshot(games, empty)["rank"].isna().all()


def test_centuries_uses_snapshot_ranks():
    games = pd.DataFrame({"objectid": [12], "name": ["Ra"], "rank": pd.array([113], dtype="Int64")})
    plays = pd.DataFrame({"date": pd.to_datetime(["2026-02-01"]), "objectid": [12], "game_name": ["Ra"],
                          "incomplete": False, "is_expansion": False})
    bands = rank_bands("Centuries", 300)

    def band_of(g):
        prog = centuries_progress(g, plays, bands, "2026-01-01", "2026-12-31")
        return [r.label for r in prog.itertuples() if r.n_played]

    live = band_of(games)
    jan1 = band_of(apply_rank_snapshot(games, pd.Series({12: 250})))
    assert len(live) == 1 and len(jan1) == 1 and live != jan1
    assert "201" in jan1[0] and "101" in live[0]


def test_repo_has_2026_snapshot():
    ranks = read_rank_snapshot(os.path.join(ROOT, "data", "ranks", "2026-01-01.csv"))
    assert len(ranks) > 20000 and ranks.min() == 1 and 12 in ranks.index


def test_rank_snapshot_workflow():
    """The Jan 1 Action runs the script for the chosen date and opens a PR with
    the built-in token (no custom secret)."""
    import re
    path = os.path.join(ROOT, ".github", "workflows", "rank-snapshot.yml")
    text = open(path, encoding="utf-8").read()
    assert '- cron: "0 6 1 * *"' in text  # the 1st of each month, 06:00 UTC
    assert "git add -A data/ranks" in text  # the new files and the removed older monthly one
    assert "workflow_dispatch:" in text
    assert 'python scripts/fetch_rank_snapshot.py "${{ steps.date.outputs.date }}"' in text
    assert "contents: write" in text and "pull-requests: write" in text
    assert "gh pr create" in text and "secrets.GITHUB_TOKEN" in text
    assert set(re.findall(r"secrets\.(\w+)", text)) == {"GITHUB_TOKEN"}
    assert "\t" not in text  # YAML forbids tabs
    # the user's date reaches the shell only through env, never pasted into the script
    assert "${{ github.event.inputs.date }}" in text.split("INPUT_DATE:")[1].splitlines()[0]


def test_trim_full():
    rows = fetch_rank_snapshot.trim_full(BEEFSACK + "7,No year,0,200,1,1,1,/x,x\n")
    assert rows == [(224517, 1, "Brass: Birmingham", "2018"), (42, 99, "Tigris, Euphrates", "1997"),
                    (12, 150, "Ra", "1999"), (7, 200, "No year", "")]


def _run(monkeypatch, tmp_path, date):
    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    big = BEEFSACK + "".join(f"{1000 + i},G{i},2001,{200 + i},1,1,1,/x,x\n" for i in range(1000))
    monkeypatch.setattr(fetch_rank_snapshot.urllib.request, "urlopen",
                        lambda url, timeout=60: Resp(big.encode()))
    assert fetch_rank_snapshot.main([date, "--out-dir", str(tmp_path)]) == 0


def test_monthly_run_keeps_only_the_newest(monkeypatch, tmp_path):
    from tierlist import read_ranks_table
    _run(monkeypatch, tmp_path, "2026-12-01")
    assert sorted(os.listdir(tmp_path)) == ["monthly"]  # not Jan 1: no challenge snapshot
    _run(monkeypatch, tmp_path, "2027-01-01")
    assert sorted(os.listdir(tmp_path / "monthly")) == ["2027-01-01.csv"]
    assert (tmp_path / "2027-01-01.csv").read_text().splitlines()[:2] == ["ID,Rank", "224517,1"]
    table = read_ranks_table(str(tmp_path / "monthly" / "2027-01-01.csv"))
    assert len(table) == 1003 and table.loc[0, "name"] == "Brass: Birmingham" and table.loc[0, "year_int"] == 2018


def test_repo_has_a_monthly_snapshot():
    from tierlist import read_ranks_table
    d = os.path.join(ROOT, "data", "ranks", "monthly")
    files = [f for f in os.listdir(d) if f.endswith(".csv")]
    assert len(files) == 1
    table = read_ranks_table(os.path.join(d, files[0]))
    assert len(table) > 20000 and table["rank"].min() == 1 and table["year_int"].notna().mean() > 0.95
