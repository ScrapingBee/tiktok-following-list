#!/usr/bin/env python3
"""Read the public follow numbers of TikTok profiles through ScrapingBee.

One request per username, render_js=false, 1 credit when it works. The numbers
come from the JSON the profile page ships for a visitor who is not signed in.
The list of accounts behind the "Following" number is not on that page, so
this module does not try to return it.

    export SCRAPINGBEE_API_KEY=...
    python tiktok_follow_client.py nasa duolingo
    python tiktok_follow_client.py --file usernames.txt --csv follows.csv --json follows.json
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone

API = "https://app.scrapingbee.com/api/v1"
DATA_RE = re.compile(
    r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', re.S
)


@dataclass
class FollowStats:
    username: str
    status: str = "pending"        # ok, unavailable, blocked, error_<http>
    nickname: str = ""
    verified: bool = False
    private: bool = False
    following: int | None = None   # accounts this profile follows
    followers: int | None = None   # accounts that follow this profile
    friends: int | None = None     # friendCount, stored as TikTok sends it
    following_visibility: int | None = None
    videos: int | None = None
    ratio: float | None = None     # followers per followed account
    checked_at: str = ""
    attempts: int = 0
    credits: int = 0


class Bee:
    """Minimal ScrapingBee HTML API caller. ScrapingBee's own 5xx is retried."""

    def __init__(self, api_key: str, retries: int = 3, timeout: int = 90):
        self.api_key = api_key
        self.retries = retries
        self.timeout = timeout

    def get(self, url: str, premium: bool = False) -> tuple[int, str, int]:
        params = {"url": url, "render_js": "false"}
        if premium:
            params["premium_proxy"] = "true"
        req = urllib.request.Request(
            API + "?" + urllib.parse.urlencode(params),
            headers={"Authorization": "Bearer " + self.api_key},
        )
        status, body, cost = 0, "", 0
        for attempt in range(self.retries):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    status, raw, headers = resp.status, resp.read(), resp.headers
            except urllib.error.HTTPError as err:
                status, raw, headers = err.code, err.read(), err.headers
            except (urllib.error.URLError, TimeoutError):
                status, raw, headers = 0, b"", {}
            body = raw.decode("utf-8", "replace")
            cost = int(headers.get("spb-cost") or 0)
            if status and status < 500:
                break
            time.sleep(2 * (attempt + 1))   # a ScrapingBee 500 is not billed
        return status, body, cost


def user_detail(html: str) -> dict | None:
    """Return the webapp.user-detail object, or None when the page is not a profile."""
    match = DATA_RE.search(html)
    if not match:
        return None
    try:
        scope = json.loads(match.group(1))["__DEFAULT_SCOPE__"]
    except (ValueError, KeyError):
        return None
    return scope.get("webapp.user-detail")


def _int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def fill(stats: FollowStats, detail: dict) -> None:
    info = detail.get("userInfo") or {}
    user = info.get("user") or {}
    if not user:
        stats.status = "unavailable"
        return
    exact = info.get("statsV2") or {}     # exact numbers, sent as strings
    rounded = info.get("stats") or {}     # rounded numbers, sent as integers
    pick = lambda key: _int(exact.get(key)) if exact.get(key) is not None else _int(rounded.get(key))
    stats.status = "ok"
    stats.nickname = user.get("nickname", "")
    stats.verified = bool(user.get("verified"))
    stats.private = bool(user.get("privateAccount"))
    stats.following_visibility = _int(user.get("followingVisibility"))
    stats.following = pick("followingCount")
    stats.followers = pick("followerCount")
    stats.friends = pick("friendCount")
    stats.videos = pick("videoCount")
    if stats.following and stats.followers is not None:
        stats.ratio = round(stats.followers / stats.following, 1)


def fetch_stats(bee: Bee, username: str, tries: int = 3, premium_fallback: bool = False) -> FollowStats:
    stats = FollowStats(username=username.strip().lstrip("@").lower())
    url = "https://www.tiktok.com/@" + urllib.parse.quote(stats.username)
    plan = [False] * tries + ([True] if premium_fallback else [])
    for premium in plan:
        stats.attempts += 1
        status, html, cost = bee.get(url, premium=premium)
        stats.credits += cost
        stats.checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        detail = user_detail(html) if status == 200 else None
        if detail is None:
            # A 200 without the data script is a challenge page. It was billed, so
            # the decision to retry comes from the content, never the status code.
            stats.status = "blocked" if status == 200 else f"error_{status}"
            continue
        fill(stats, detail)
        return stats
    return stats


def read_usernames(args) -> list[str]:
    names = list(args.usernames)
    if args.file:
        with open(args.file, encoding="utf-8") as handle:
            names += [line.strip() for line in handle if line.strip() and not line.startswith("#")]
    seen, out = set(), []
    for name in names:
        key = name.lstrip("@").lower()
        if key and key not in seen:
            seen.add(key)
            out.append(key)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Public TikTok following and follower counts by username.")
    parser.add_argument("usernames", nargs="*")
    parser.add_argument("--file", help="text file, one username per line")
    parser.add_argument("--csv", help="write rows to this CSV file")
    parser.add_argument("--json", help="write rows to this JSON file")
    parser.add_argument("--premium-fallback", action="store_true",
                        help="one premium proxy attempt (10 credits) after the classic tries fail")
    args = parser.parse_args()

    api_key = os.environ.get("SCRAPINGBEE_API_KEY")
    if not api_key:
        sys.exit("set SCRAPINGBEE_API_KEY first")
    names = read_usernames(args)
    if not names:
        parser.error("give at least one username or --file")

    bee = Bee(api_key)
    rows = []
    for name in names:
        row = fetch_stats(bee, name, premium_fallback=args.premium_fallback)
        rows.append(row)
        if row.status == "ok":
            ratio = f"{row.ratio:,.1f}" if row.ratio is not None else "-"
            print(f"@{row.username:<16} following {row.following:>6,}  followers {row.followers:>12,}  "
                  f"ratio {ratio:>12}  tries {row.attempts}  credits {row.credits}")
        else:
            print(f"@{row.username:<16} {row.status}  tries {row.attempts}  credits {row.credits}")
    print(f"{len(rows)} usernames, {sum(r.status == 'ok' for r in rows)} read, "
          f"{sum(r.credits for r in rows)} credits")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=[f.name for f in fields(FollowStats)])
            writer.writeheader()
            writer.writerows(asdict(r) for r in rows)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump([asdict(r) for r in rows], handle, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
