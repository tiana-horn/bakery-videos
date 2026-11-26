#!/usr/bin/env python3
"""Approve or reject videos in a batch before anything is scheduled.

Nothing in this pipeline posts by itself. A batch stays "pending" until it is approved here,
and only "approved" posts are ever handed to the scheduler.

Usage:
  python approve.py ../queue/black-friday-2026.json --list
  python approve.py ../queue/black-friday-2026.json --all              # weekly batch: approve everything
  python approve.py ../queue/black-friday-2026.json --ids bf-01 bf-03  # approve some
  python approve.py ../queue/black-friday-2026.json --reject bf-02 --note "swap the clip"
  python approve.py ../queue/black-friday-2026.json --ready            # list what is approved and not yet scheduled
  python approve.py ../queue/week-2026-11-30.json --topup 10           # next approved posts to queue, up to 10 per channel
  python approve.py ../queue/week-2026-11-30.json --mark-scheduled bf-01 bf-02

Buffer's free plan holds 10 scheduled posts per channel, so a week of 3 a day goes in as two or
three top-ups. Pass --topup the number of free slots per channel.
"""
import argparse
import datetime as dt
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queue")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--ids", nargs="*", default=[])
    ap.add_argument("--reject", nargs="*", default=[])
    ap.add_argument("--note", default="")
    ap.add_argument("--ready", action="store_true")
    ap.add_argument("--topup", type=int, default=0, help="free Buffer slots per channel")
    ap.add_argument("--mark-scheduled", nargs="*", default=[])
    a = ap.parse_args()

    path = Path(a.queue)
    q = json.loads(path.read_text())
    now = dt.datetime.now().isoformat(timespec="seconds")
    changed = False
    for p in q["posts"]:
        if p.get("preview_only") and (a.all or p["id"] in a.ids):
            print(f"skip {p['id']}: style preview without a stock clip, it can't be approved for posting")
            continue
        if a.all or p["id"] in a.ids:
            if p["status"] == "pending":
                p.update(status="approved", approved_at=now)
                changed = True
        if p["id"] in a.mark_scheduled and p["status"] == "approved":
            p.update(status="scheduled", scheduled_at=now)
            changed = True
        if p["id"] in a.reject:
            p.update(status="rejected", rejected_at=now, note=a.note)
            changed = True
    if changed:
        path.write_text(json.dumps(q, indent=2, ensure_ascii=False))

    if a.topup:
        approved = sorted((p for p in q["posts"] if p["status"] == "approved"), key=lambda p: p.get("slot") or "")
        for ch in sorted({c for p in approved for c in p["channels"]}):
            nxt = [p for p in approved if ch in p["channels"]][:a.topup]
            print(f"{ch}: queue {len(nxt)} -> " + ", ".join(f"{p['id']} @ {p.get('slot')}" for p in nxt))
        return
    rows = [p for p in q["posts"] if not a.ready or p["status"] == "approved"]
    for p in rows:
        print(f"{p['status']:9} {p['id']:32} {p.get('slot') or p.get('suggested_day') or '':18} {', '.join(p['channels'])}")
    print(f"{sum(p['status']=='approved' for p in q['posts'])} approved, "
          f"{sum(p['status']=='pending' for p in q['posts'])} pending, "
          f"{sum(p['status']=='rejected' for p in q['posts'])} rejected")


if __name__ == "__main__":
    main()
