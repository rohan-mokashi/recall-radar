"""Backtest on airbag-inflator rupture recalls since 2010.

Stage 1 (this file, `fetch`): pick the inflator rupture recalls from the bulk
file, fetch each recall's record and its Part 573 reports, and extract the
supplier(s). Output: data/processed/inflator_recalls.csv

Usage:  python scripts/inflator_backtest.py fetch [--limit N]
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from recall_radar.fetch import cached_record, cached_report_text, reports_oldest_first  # noqa: E402
from recall_radar.nhtsa_flat import iter_rows  # noqa: E402
from recall_radar.part573 import parse  # noqa: E402

OUT = ROOT / "data" / "processed" / "inflator_recalls.csv"
MAX_REPORTS_TRIED = 3


def select_campaigns() -> dict[str, dict]:
    """Vehicle/equipment recalls whose component or text is an inflator and
    whose text describes a rupture or explosion."""
    camps: dict[str, dict] = {}
    for r in iter_rows():
        text = " ".join((r["DESC_DEFECT"], r["NOTES"], r["CORRECTIVE_ACTION"]))
        if "INFLATOR" not in r["COMPNAME"].upper() and "inflator" not in text.lower():
            continue
        if not re.search(r"ruptur|explod|metal fragment", text, re.I):
            continue
        c = camps.setdefault(r["CAMPNO"], {
            "campno": r["CAMPNO"], "report_date": r["RCDATE"], "filer": r["MFGNAME"],
            "makes": set(), "units": r["POTAFF"], "influenced_by": r["INFLUENCED_BY"],
            "component": r["MFR_COMP_DESC"] or r["COMPNAME"],
        })
        c["makes"].add(r["MAKETXT"])
    return camps


def fetch(limit: int | None) -> None:
    camps = select_campaigns()
    print(f"{len(camps)} inflator rupture recalls selected", flush=True)
    rows = []
    for i, (campno, c) in enumerate(sorted(camps.items(), key=lambda kv: kv[1]["report_date"])):
        if limit and i >= limit:
            break
        row = {**c, "makes": ";".join(sorted(c["makes"])), "investigations": "",
               "supplier": "", "supplier_country": "", "supplier_tier": "", "all_suppliers": "",
               "report_file": "", "reports_available": 0, "status": ""}
        try:
            rec = cached_record(campno)
        except Exception as e:  # network or API error: record it and move on
            row["status"] = f"record error: {e}"
            rows.append(row)
            continue
        if rec is None:
            row["status"] = "no record"
            rows.append(row)
            continue
        row["investigations"] = ";".join(i.get("nhtsaId", "") for i in (rec.get("investigations") or []))
        reports = reports_oldest_first(rec)
        row["reports_available"] = len(reports)
        row["status"] = "no 573 report" if not reports else "no supplier in text"
        for doc in reports[:MAX_REPORTS_TRIED]:
            try:
                text = cached_report_text(doc)
            except Exception as e:
                row["status"] = f"download error: {e}"
                continue
            parsed = parse(text)
            if parsed.suppliers:
                row["supplier"] = parsed.suppliers[0].name
                row["supplier_country"] = parsed.suppliers[0].country
                row["supplier_tier"] = parsed.suppliers[0].tier
                row["all_suppliers"] = " | ".join(s.name for s in parsed.suppliers)
                row["report_file"] = doc["fileName"]
                row["status"] = "ok"
                break
            if not text.strip():
                row["status"] = "no text (scanned PDF?)"
        rows.append(row)
        if (i + 1) % 25 == 0:
            ok = sum(r["status"] == "ok" for r in rows)
            print(f"  {i + 1} done, suppliers found for {ok}", flush=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    ok = sum(r["status"] == "ok" for r in rows)
    print(f"wrote {OUT} ({len(rows)} recalls, suppliers found for {ok})")


def _days(a: str, b: str) -> int:
    from datetime import date
    da = date(int(a[:4]), int(a[4:6]), int(a[6:8]))
    db = date(int(b[:4]), int(b[4:6]), int(b[6:8]))
    return (db - da).days


def analyse() -> None:
    """For each supplier, ask: when a carmaker first recalled that supplier's
    inflators, had another carmaker (or the supplier itself) already filed a
    public recall naming the same supplier? If so, by how many days?"""
    from collections import defaultdict
    from statistics import median

    from recall_radar import names

    with open(OUT, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # NHTSA investigations whose subject supplier is stated in the investigation
    # itself. Used only when the 573 report has no supplier section, and
    # labelled "via investigation" so it is never mistaken for a report field.
    investigation_supplier = {"EA16003": "ARC Automotive", "EA15001": "Takata", "PE14016": "Takata"}

    # Manual reviews (a person or Claude read the report). Kept only if the
    # quote appears word for word in the cited report.
    from recall_radar.fetch import REPORTS
    from recall_radar.llm_extract import quote_found
    reviews = {}
    review_file = ROOT / "data" / "manual" / "supplier_reviews.csv"
    if review_file.exists():
        with open(review_file, encoding="utf-8") as f:
            for rv in csv.DictReader(f):
                txt = (REPORTS / rv["report_file"]).with_suffix(".txt")
                if txt.exists() and quote_found(rv["quote"], txt.read_text(encoding="utf-8", errors="replace")):
                    reviews[rv["campno"]] = rv
                else:
                    print(f"REJECTED review {rv['campno']}: quote not found in {rv['report_file']}")

    events = []  # (date, supplier, carmaker, campno)
    unknown = []
    source_counts = defaultdict(int)
    for r in rows:
        filer_is_supplier = names.is_supplier_filer(r["filer"])
        sup, source = names.supplier(r["supplier"]), "573 report"
        if not sup and filer_is_supplier:
            sup, source = names.supplier(r["filer"]), "supplier filed the recall"
        if not sup and r["campno"] in reviews:
            sup, source = names.supplier(reviews[r["campno"]]["supplier"]), "manual review"
        if not sup:
            for inv in r["investigations"].split(";"):
                if inv in investigation_supplier:
                    sup, source = investigation_supplier[inv], f"via investigation {inv}"
                    break
        if not sup:
            unknown.append(r)
            continue
        source_counts[source.split(" EA")[0].split(" PE")[0]] += 1
        who = "(supplier's own recall)" if filer_is_supplier else names.carmaker(r["filer"])
        events.append((r["report_date"], sup, who, r["campno"]))

    by_sup = defaultdict(list)
    for e in sorted(events):
        by_sup[e[1]].append(e)

    out_rows = []
    print(f"\nRecalls with a supplier: {len(events)} of {len(rows)}; without: {len(unknown)}")
    print("Supplier source:", dict(source_counts))
    print("Unresolved:", [(r["campno"], r["filer"][:20]) for r in unknown])
    print("\n=== Per supplier ===")
    for sup, evs in sorted(by_sup.items(), key=lambda kv: -len(kv[1])):
        carmakers = sorted({e[2] for e in evs if not e[2].startswith("(")})
        first = evs[0]
        warned, leads = 0, []
        for cm in carmakers:
            first_cm = min(e[0] for e in evs if e[2] == cm)
            earlier = [e for e in evs if e[0] < first_cm and e[2] != cm]
            row = {"supplier": sup, "carmaker": cm, "first_recall": first_cm,
                   "first_campaign": min((e for e in evs if e[2] == cm))[3],
                   "earlier_signal": "", "earlier_signal_by": "", "earlier_campaign": "", "lead_days": ""}
            if earlier:
                warned += 1
                lead = _days(earlier[0][0], first_cm)
                leads.append(lead)
                row.update(earlier_signal=earlier[0][0], earlier_signal_by=earlier[0][2],
                           earlier_campaign=earlier[0][3], lead_days=lead)
            out_rows.append(row)
        if len(evs) < 2 and len(carmakers) < 2:
            continue
        med = f"{median(leads):.0f} days" if leads else "n/a"
        print(f"{sup}: {len(evs)} recalls, {len(carmakers)} carmakers; first public recall "
              f"{first[0]} by {first[2]} ({first[3]}); carmakers with an earlier public signal: "
              f"{warned}/{len(carmakers)}, median lead {med}")

    dest = OUT.parent / "backtest_by_carmaker.csv"
    with open(dest, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    print(f"\nwrote {dest}")
    raw_names = sorted({r["supplier"] for r in rows if r["supplier"]})
    print("\nRaw supplier spellings seen:", len(raw_names))
    for n in raw_names:
        print(f"  {n!r} -> {names.supplier(n)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["fetch", "analyse"])
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    if a.stage == "fetch":
        fetch(a.limit)
    else:
        analyse()
