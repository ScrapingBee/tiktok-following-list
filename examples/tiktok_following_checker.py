#!/usr/bin/env python3
"""A following checker that keeps history.

Each run appends one row per username to a CSV file and prints what changed
since the previous row for that username. Run it from cron or a scheduled job.
It reports that a count moved. It cannot say which account was added or
removed, because the page a signed out visitor gets carries only the numbers.

    export SCRAPINGBEE_API_KEY=...
    python tiktok_following_checker.py --file usernames.txt --history history.csv
    python tiktok_following_checker.py nasa --history history.csv --alert-following 1
"""
from __future__ import annotations

import argparse
import csv
import os
import sys

from tiktok_follow_client import Bee, fetch_stats, read_usernames

COLUMNS = ["checked_at", "username", "following", "followers", "friends", "credits"]


def last_rows(path: str) -> dict[str, dict]:
    """Newest stored row per username."""
    latest: dict[str, dict] = {}
    if not os.path.exists(path):
        return latest
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            latest[row["username"]] = row
    return latest


def append_rows(path: str, rows: list[dict]) -> None:
    new_file = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


def delta(now: int | None, before: str | None) -> int | None:
    if now is None or before in (None, ""):
        return None
    return now - int(before)


def signed(value: int | None) -> str:
    return "first run" if value is None else f"{value:+,}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Track TikTok following and follower counts over time.")
    parser.add_argument("usernames", nargs="*")
    parser.add_argument("--file", help="text file, one username per line")
    parser.add_argument("--history", default="following_history.csv")
    parser.add_argument("--alert-following", type=int, default=0, metavar="N",
                        help="exit with code 2 when any following count moved by N or more")
    args = parser.parse_args()

    api_key = os.environ.get("SCRAPINGBEE_API_KEY")
    if not api_key:
        sys.exit("set SCRAPINGBEE_API_KEY first")
    names = read_usernames(args)
    if not names:
        parser.error("give at least one username or --file")

    previous = last_rows(args.history)
    bee = Bee(api_key)
    stored, alerts, credits = [], [], 0
    for name in names:
        stats = fetch_stats(bee, name)
        credits += stats.credits
        if stats.status != "ok":
            print(f"@{stats.username:<16} {stats.status}, nothing stored")
            continue
        old = previous.get(stats.username, {})
        d_following = delta(stats.following, old.get("following"))
        d_followers = delta(stats.followers, old.get("followers"))
        print(f"@{stats.username:<16} following {stats.following:>6,} ({signed(d_following)})  "
              f"followers {stats.followers:>12,} ({signed(d_followers)})"
              + (f"  since {old['checked_at']}" if old else ""))
        if args.alert_following and d_following is not None and abs(d_following) >= args.alert_following:
            alerts.append(f"@{stats.username} following moved {d_following:+,}")
        stored.append({"checked_at": stats.checked_at, "username": stats.username,
                       "following": stats.following, "followers": stats.followers,
                       "friends": stats.friends, "credits": stats.credits})
    append_rows(args.history, stored)
    print(f"{len(stored)} rows appended to {args.history}, {credits} credits")
    for line in alerts:
        print("ALERT " + line)
    return 2 if alerts else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
