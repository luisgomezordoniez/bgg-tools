"""Save BGG's overall board game ranks for one day as data/ranks/YYYY-MM-DD.csv.

The ranks come from https://github.com/beefsack/bgg-ranking-historicals, which
saves BGG's ranked games every day at about 01:00 UTC. Only ID and Rank are
kept (the app reads nothing else), so the file is small enough for the repo.

Usage (on Jan 1, for the year's challenges):
    python scripts/fetch_rank_snapshot.py 2027-01-01
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import os
import sys
import urllib.request

SOURCE = "https://raw.githubusercontent.com/beefsack/bgg-ranking-historicals/master/{date}.csv"
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "ranks")


def trim(text: str) -> list[tuple[int, int]]:
    """(ID, Rank) rows from beefsack's CSV text, sorted by rank. Rows without a
    numeric ID or rank are skipped."""
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        try:
            rows.append((int(r["ID"]), int(r["Rank"])))
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(rows, key=lambda x: (x[1], x[0]))


def write(rows, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ID", "Rank"])
        w.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("date", help="YYYY-MM-DD, e.g. 2027-01-01")
    ap.add_argument("--out-dir", default=OUT_DIR)
    args = ap.parse_args(argv)
    date = dt.date.fromisoformat(args.date).isoformat()
    url = SOURCE.format(date=date)
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            text = resp.read().decode("utf-8")
    except Exception as e:  # noqa: BLE001
        print(f"Couldn't download {url}: {e}", file=sys.stderr)
        return 1
    rows = trim(text)
    if len(rows) < 1000:
        print(f"Only {len(rows)} ranked games in {url}; not saving.", file=sys.stderr)
        return 1
    path = os.path.join(args.out_dir, f"{date}.csv")
    write(rows, path)
    print(f"Saved {len(rows)} ranks to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
