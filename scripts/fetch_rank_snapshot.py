"""Save BGG's overall board game ranks for one day.

The ranks come from https://github.com/beefsack/bgg-ranking-historicals, which
saves BGG's ranked games every day at about 01:00 UTC. Two files:

* data/ranks/monthly/YYYY-MM-DD.csv (ID, Rank, Name, Year): the Tiers tab's
  BGG Top N and By year published. Only the newest one is kept, so the repo
  doesn't grow by a megabyte a month.
* data/ranks/YYYY-01-01.csv (ID, Rank), on Jan 1 only: the challenges' "Jan 1
  snapshot" ranking. These are kept for every year.

Usage (on the 1st of each month):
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


def trim_full(text: str) -> list[tuple[int, int, str, str]]:
    """(ID, Rank, Name, Year) rows from beefsack's CSV text, sorted by rank. Year
    is "" when BGG has none (0 or missing)."""
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        try:
            gid, rank = int(r["ID"]), int(r["Rank"])
        except (KeyError, TypeError, ValueError):
            continue
        year = (r.get("Year") or "").strip()
        year = year if year.lstrip("-").isdigit() and int(year) != 0 else ""
        rows.append((gid, rank, (r.get("Name") or "").strip(), year))
    return sorted(rows, key=lambda x: (x[1], x[0]))


def write(rows, path: str, header=("ID", "Rank")) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


MONTHLY_HEADER = ("ID", "Rank", "Name", "Year")


def prune_monthly(monthly_dir: str, keep: str) -> list[str]:
    """Delete the monthly snapshots other than ``keep`` (a file name); returns
    the names deleted."""
    gone = []
    for name in sorted(os.listdir(monthly_dir)):
        if name.endswith(".csv") and name != keep:
            os.remove(os.path.join(monthly_dir, name))
            gone.append(name)
    return gone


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
    rows = trim_full(text)
    if len(rows) < 1000:
        print(f"Only {len(rows)} ranked games in {url}; not saving.", file=sys.stderr)
        return 1
    monthly_dir = os.path.join(args.out_dir, "monthly")
    path = os.path.join(monthly_dir, f"{date}.csv")
    write(rows, path, MONTHLY_HEADER)
    print(f"Saved {len(rows)} ranks with names and years to {path}")
    for name in prune_monthly(monthly_dir, f"{date}.csv"):
        print(f"Removed the older monthly snapshot {name}")
    if date.endswith("-01-01"):
        path = os.path.join(args.out_dir, f"{date}.csv")
        write([(r[0], r[1]) for r in rows], path)
        print(f"Saved {len(rows)} ranks to {path} (challenges' Jan 1 snapshot)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
