"""Review the supplier history built by the backfill.

    python scripts/review_backfill.py            # prints a Markdown report
    python scripts/review_backfill.py --sample 20  # also writes a spot-check list

Reads data/state/ (or RECALL_RADAR_STATE). Answers three questions:
1. Coverage: how often does a Part 573 report name a supplier, by year and carmaker?
2. Shared suppliers: which outside suppliers appear at the most carmakers?
3. Replay: had the daily agent run over this period, which alerts would it have sent?
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from recall_radar import watch  # noqa: E402
from recall_radar.watch import areas, find_exposure  # noqa: E402

SPOT_CHECK = ROOT / "data" / "processed" / "backfill_spot_check.csv"


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "–"


def table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--first-year", type=int, default=2023)
    ap.add_argument("--sample", type=int, default=0, help="write this many rows to check by hand")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    state = watch.State.load()
    vehicle = lambda campno: campno[2:3] == "V"  # noqa: E731  (E = equipment filed by a supplier)
    proc = [p for p in state.processed.values()
            if p["report_date"][:4] >= str(args.first_year) and vehicle(p["campno"])]
    rows = [r for r in state.rows if r["report_date"][:4] >= str(args.first_year) and vehicle(r["campno"])]
    by_camp = defaultdict(list)
    for r in rows:
        by_camp[r["campno"]].append(r)
    maker_of = {r["campno"]: r["carmaker"] for r in rows}

    out = [f"# Backfill review ({args.first_year} onwards)\n"]

    # 1. coverage -------------------------------------------------------
    status = Counter(p["status"] for p in proc)
    n = len(proc)
    out.append("## 1. Coverage\n")
    out.append(f"{n:,} vehicle recalls checked. Supplier named: {status['supplier']:,} ({pct(status['supplier'], n)}); "
               f"report read but no supplier: {status['no_supplier']:,} ({pct(status['no_supplier'], n)}); "
               f"no report found: {status['no_report']:,} ({pct(status['no_report'], n)}); "
               f"still waiting: {status['waiting']:,}.\n")
    years = sorted({p["report_date"][:4] for p in proc})
    out.append(table(["Year", "Recalls", "Supplier named", "Share"],
                     [[y, sum(p["report_date"][:4] == y for p in proc),
                       sum(p["report_date"][:4] == y and p["status"] == "supplier" for p in proc),
                       pct(sum(p["report_date"][:4] == y and p["status"] == "supplier" for p in proc),
                           sum(p["report_date"][:4] == y for p in proc))] for y in years]))
    out.append("")

    # carmaker coverage needs the carmaker for recalls with no supplier too: use the bulk file
    try:
        camps = watch.load_campaigns(watch.download_bulk())
        maker = {k: watch.names.carmaker(c.filer) for k, c in camps.items()}
    except Exception as e:  # offline: fall back to recalls with a supplier only
        print(f"(bulk file unavailable: {e}; carmaker table covers named suppliers only)", file=sys.stderr)
        maker = maker_of
    per = defaultdict(Counter)
    for p in proc:
        per[maker.get(p["campno"], "?")][p["status"]] += 1
    top = sorted(per.items(), key=lambda kv: -sum(kv[1].values()))[:20]
    out.append("\nTop 20 filers by number of recalls:\n")
    out.append(table(["Carmaker", "Recalls", "Supplier named", "Share", "In-house share of named"],
                     [[m, sum(c.values()), c["supplier"], pct(c["supplier"], sum(c.values())),
                       pct(sum(1 for k, rs in by_camp.items() if maker.get(k) == m
                               and all(r["in_house"] == "yes" for r in rs)),
                           c["supplier"])] for m, c in top]))
    out.append("")

    # 2. shared suppliers ----------------------------------------------
    outside = [r for r in rows if r["in_house"] != "yes" and r["supplier_key"]
               and r["carmaker"] != watch.OWN_RECALL]
    sup = defaultdict(lambda: {"makers": set(), "recalls": set(), "units": 0, "areas": Counter(), "name": ""})
    for r in outside:
        s = sup[r["supplier_key"]]
        s["name"] = s["name"] or r["supplier"]
        s["makers"].add(r["carmaker"])
        if r["campno"] not in s["recalls"]:
            s["units"] += int(r["units"] or 0)
        s["recalls"].add(r["campno"])
        s["areas"].update(areas(r["components"]))
    shared = sorted(sup.values(), key=lambda s: (-len(s["makers"]), -len(s["recalls"])))
    multi = [s for s in shared if len(s["makers"]) >= 2]
    out.append("## 2. Outside suppliers named by two or more carmakers\n")
    out.append(f"{len(sup):,} distinct outside suppliers; {len(multi):,} appear at two or more carmakers.\n")
    out.append(table(["Supplier", "Carmakers", "Recalls", "Vehicles", "Main part areas", "Carmaker names"],
                     [[s["name"], len(s["makers"]), len(s["recalls"]), f"{s['units']:,}",
                       ", ".join(a.title() for a, _ in s["areas"].most_common(2)),
                       ", ".join(sorted(s["makers"]))[:120]] for s in multi[:25]]))
    out.append("")

    # 3. replay ----------------------------------------------------------
    history = [r for r in state.rows if r["report_date"][:4] < str(args.first_year)]
    alerts = []
    for campno in sorted(by_camp, key=lambda k: (by_camp[k][0]["report_date"], k)):
        best = None
        for r in by_camp[campno]:
            e = find_exposure(r, history)
            if e and e.strong and (best is None or len(e.strong) > len(best.strong)):
                best = e
        if best:
            alerts.append(best)
        history.extend(by_camp[campno])
    per_month = Counter(e.row["report_date"][:7] for e in alerts)
    out.append("## 3. Replay: alerts the agent would have sent\n")
    sized = [e for e in alerts if int(e.row["units"] or 0) >= watch.MIN_ALERT_UNITS]
    out.append(f"{len(alerts)} recalls match an earlier recall of the same kind of part from the same "
               f"supplier at another carmaker — about {len(alerts) / max(len(per_month), 1):.1f} per month in "
               f"the months with any. {len(sized)} of them cover {watch.MIN_ALERT_UNITS:,} vehicles or more "
               f"and would have been sent as alerts; the rest go in the Monday summary.\n")
    big = sorted(alerts, key=lambda e: -int(e.row["units"] or 0))[:15]
    out.append(table(["Recall", "Filed", "Carmaker", "Supplier", "Part area", "Vehicles", "Earlier at"],
                     [[e.row["recall_id"], e.row["report_date"], e.row["carmaker"], e.row["supplier"],
                       ", ".join(sorted(a.title() for a in areas(e.row["components"]))),
                       f"{int(e.row['units'] or 0):,}",
                       ", ".join(sorted({h["carmaker"] for h in e.strong}))[:80]] for e in big]))
    out.append("")
    by_sup = Counter(e.row["supplier"] for e in alerts)
    out.append("Suppliers behind the most alerts: " +
               ", ".join(f"{s} ({k})" for s, k in by_sup.most_common(10)) + ".\n")

    print("\n".join(out))

    if args.sample:
        pool = [r for r in rows if r["source"] == "Part 573 report" and r["report_url"]]
        pick = random.Random(args.seed).sample(pool, min(args.sample, len(pool)))
        SPOT_CHECK.parent.mkdir(parents=True, exist_ok=True)
        with SPOT_CHECK.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["recall_id", "carmaker", "supplier", "supplier_as_written", "in_house",
                        "report_file", "report_url"])
            for r in pick:
                w.writerow([r["recall_id"], r["carmaker"], r["supplier"], r["supplier_as_written"],
                            r["in_house"], r["report_file"], r["report_url"]])
        print(f"(wrote {len(pick)} rows to {SPOT_CHECK.relative_to(ROOT)})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
