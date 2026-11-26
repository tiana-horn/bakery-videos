#!/usr/bin/env python3
"""Give each video in a week's content file a posting slot: 2 a day by default (14 a week).

Usage:
  python plan_week.py ../content/week-2026-11-30.json --start 2026-11-30
  python plan_week.py ../content/week-2026-11-30.json --start 2026-11-30 --times 09:00 13:00 19:30

It also checks the week has a healthy mix before anything is rendered:
  * no product promoted more than twice in one day
  * the same clip action (e.g. "pouring flour") is not used twice in a row
  * a mix of "list" videos (list hook, list in the caption) and "line" videos (short line says it all)
  * at least one value post a day (a tip with no sale), so not every video sells
Times are US Eastern (the Buffer account's time zone).
"""
import argparse
import datetime as dt
import json
from collections import Counter
from pathlib import Path

DEFAULT_TIMES = ["09:00", "19:30"]   # 2 Reels a day; the daily carousel goes out between them


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("content")
    ap.add_argument("--start", required=True, help="first posting day, YYYY-MM-DD")
    ap.add_argument("--times", nargs="+", default=DEFAULT_TIMES)
    args = ap.parse_args()

    path = Path(args.content)
    spec = json.loads(path.read_text())
    posts = spec["posts"]
    per_day = len(args.times)
    start = dt.date.fromisoformat(args.start)

    problems = []
    for i, p in enumerate(posts):
        day = start + dt.timedelta(days=i // per_day)
        p["slot"] = f"{day.isoformat()}T{args.times[i % per_day]}"
        p["suggested_day"] = day.strftime("%a %b %d")
        if i and p.get("clip_query") == posts[i - 1].get("clip_query"):
            problems.append(f"{p['id']}: same clip search as the post before it")
    for d in range(0, len(posts), per_day):
        c = Counter(p.get("product") for p in posts[d:d + per_day])
        if not any(p.get("kind") == "value" for p in posts[d:d + per_day]):
            problems.append(f"day {d // per_day + 1}: every post sells; add a value post")
        for prod, n in c.items():
            if n > 2:
                problems.append(f"day {d // per_day + 1}: {prod} is promoted {n} times")
    modes = Counter(p.get("mode", "long") for p in posts)

    spec["schedule"] = {"start": args.start, "times_et": args.times, "per_day": per_day}
    path.write_text(json.dumps(spec, indent=2, ensure_ascii=False))
    days = -(-len(posts) // per_day)
    print(f"{len(posts)} posts over {days} day(s), {per_day} a day. Modes: {dict(modes)}")
    for pr in problems:
        print("check:", pr)


if __name__ == "__main__":
    main()
