"""The website's live feed: a small JSON file written after each daily run.

The site fetches data/state/feed.json from GitHub when a visitor opens it,
so it stays current without a new deploy. Everything in it comes from
supplier_rows.csv, and every recall carries its NHTSA page and report file.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from . import watch
from .watch import MIN_ALERT_UNITS, OWN_RECALL, find_exposure, nhtsa_page

FEED = watch.STATE / "feed.json"
MATCH_DAYS = 365          # matches from the last year
MAX_MATCHES = 40
MAX_LATEST = 40
MAX_LISTED = 5            # earlier recalls listed per match


def _part(r: dict[str, str]) -> str:
    return (r["parts"].split("|")[0] or r["components"].split("|")[0].split(":")[-1]).strip()


def _cite(r: dict[str, str]) -> dict:
    return {"id": r["recall_id"], "campno": r["campno"], "date": r["report_date"], "carmaker": r["carmaker"],
            "part": _part(r), "units": int(r["units"] or 0), "reportFile": r["report_file"],
            "reportUrl": r["report_url"], "nhtsaUrl": nhtsa_page(r["campno"])}


def build_feed(state: watch.State, today: date) -> dict:
    vehicle = [r for r in state.rows if r["campno"][2:3] == "V" and r["carmaker"] != OWN_RECALL]
    rows = sorted(vehicle, key=lambda r: (r["report_date"], r["campno"]))
    since = (today - timedelta(days=MATCH_DAYS)).isoformat()

    # Replay in date order so each recall is compared only with what came before it.
    matches, history, seen = [], [], set()
    for r in rows:
        if r["report_date"] >= since and r["campno"] not in seen:
            e = find_exposure(r, history)
            if e and e.strong:
                seen.add(r["campno"])
                item = _cite(r)
                item.update(
                    supplier=r["supplier"], supplierAsWritten=r["supplier_as_written"], models=r["models"],
                    alerted=int(r["units"] or 0) >= MIN_ALERT_UNITS,
                    earlier=[_cite(h) for h in e.strong[:MAX_LISTED]],
                    moreEarlier=max(0, len(e.strong) - MAX_LISTED),
                    earlierCarmakers=len({h["carmaker"] for h in e.strong}),
                    sameAreaOtherPart=len(e.area))
                matches.append(item)
        history.append(r)
    matches.sort(key=lambda m: (m["date"], m["campno"]), reverse=True)

    latest, done = [], set()
    for r in reversed(rows):
        if r["campno"] in done:
            continue
        done.add(r["campno"])
        item = _cite(r)
        item.update(supplier=r["supplier"], inHouse=r["in_house"] == "yes")
        latest.append(item)
        if len(latest) >= MAX_LATEST:
            break

    checked = [p for p in state.processed.values() if p["campno"][2:3] == "V" and p["report_date"] >= "2023"]
    named = sum(p["status"] == "supplier" for p in checked)
    makers = {}
    for r in vehicle:
        if r["in_house"] != "yes" and r["supplier_key"] and r["report_date"] >= "2023":
            makers.setdefault(r["supplier_key"], set()).add(r["carmaker"])
    return {
        "generated": today.isoformat(),
        "minAlertUnits": MIN_ALERT_UNITS,
        "counts": {
            "recallsChecked": len(checked), "supplierNamed": named,
            "waiting": sum(p["status"] == "waiting" for p in state.processed.values()),
            "sharedSuppliers": sum(len(m) >= 2 for m in makers.values()),
            "matchesLastYear": len(matches),
            "alertsLastYear": sum(m["alerted"] for m in matches),
        },
        "matches": matches[:MAX_MATCHES],
        "latest": latest,
    }


def write_feed(state: watch.State, today: date, path: Path = FEED) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(build_feed(state, today), ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)
    return path
