"""Recall Radar daily agent.

    python scripts/agent.py seed                 # start history from the airbag results
    python scripts/agent.py daily --dry-run      # check new recalls, print messages
    python scripts/agent.py daily                # same, and send to Telegram
    python scripts/agent.py backfill 2023 2026   # build supplier history (sends nothing)
    python scripts/agent.py recheck 2023 2026    # read "no supplier" reports again
    python scripts/agent.py feed --site          # rewrite the website feed (and the site's copy)

Runs on GitHub Actions (.github/workflows/). State is in data/state/.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import shutil  # noqa: E402

from recall_radar import feed, notify, watch  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    sub.add_parser("ping", help="send a test message to Telegram")
    d = sub.add_parser("daily")
    d.add_argument("--dry-run", action="store_true", help="print messages instead of sending")
    d.add_argument("--max", type=int, default=None, help="check at most this many recalls")
    d.add_argument("--today", default=None, help="pretend today is YYYY-MM-DD (testing)")
    b = sub.add_parser("backfill")
    b.add_argument("first_year", type=int)
    b.add_argument("last_year", type=int)
    b.add_argument("--max-minutes", type=float, default=330)
    r = sub.add_parser("recheck", help="read again the reports marked 'no supplier'")
    r.add_argument("first_year", type=int)
    r.add_argument("last_year", type=int)
    r.add_argument("--max-minutes", type=float, default=100)
    r.add_argument("--dry-run", action="store_true", help="print messages instead of sending")
    f = sub.add_parser("feed", help="rewrite data/state/feed.json for the website")
    f.add_argument("--site", action="store_true", help="also copy it into site/data/ for the next build")
    args = ap.parse_args()

    today = datetime.now(timezone.utc).date()
    if args.cmd == "ping":
        if not notify.configured():
            print("Telegram is not configured (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID)")
            return 2
        state = watch.State.load()
        notify.send_telegram(
            "<b>Recall Radar is connected</b>\n"
            f"Supplier history so far: {len(state.rows):,} suppliers from {len(state.processed):,} recalls.\n"
            "You will get an alert when a new recall names a supplier already seen at another "
            "carmaker in the same part area, and a summary every Monday.")
        print("test message sent")
        return 0
    if args.cmd == "seed":
        n = watch.seed_from_site(ROOT / "site" / "data" / "recall-radar.json", today)
        print(f"seeded {n} airbag recalls")
    elif args.cmd in ("daily", "recheck"):
        if getattr(args, "today", None):
            today = date.fromisoformat(args.today)
        if args.dry_run:
            send = notify.print_message
        elif notify.configured():
            send = notify.send_telegram
        else:
            print("Telegram is not configured (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID); use --dry-run")
            return 2
        if args.cmd == "daily":
            print(watch.run_daily(today, send, max_recalls=args.max))
        else:
            print(watch.run_recheck(args.first_year, args.last_year, today, send, args.max_minutes))
    elif args.cmd == "backfill":
        print(watch.run_backfill(args.first_year, args.last_year, today, args.max_minutes))
    if args.cmd in ("daily", "backfill", "recheck", "feed"):
        path = feed.write_feed(watch.State.load(), today)
        print(f"feed written: {path}")
        if args.cmd == "feed" and args.site:
            shutil.copyfile(path, ROOT / "site" / "data" / "feed.json")
            print("copied to site/data/feed.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
