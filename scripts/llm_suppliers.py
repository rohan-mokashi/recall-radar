"""Name suppliers with Claude for recalls the text rules could not resolve.

    python scripts/llm_suppliers.py --dry-run          # no API calls; cost estimate
    python scripts/llm_suppliers.py --budget-usd 2.00  # real run, stops at the budget

Input:  data/processed/inflator_recalls.csv (rows with status != ok)
Output: data/processed/llm_suppliers.csv, plus data/processed/claude_usage.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from recall_radar import llm_extract as lx  # noqa: E402
from recall_radar.fetch import cached_record, cached_report_text, reports_oldest_first  # noqa: E402

IN = ROOT / "data" / "processed" / "inflator_recalls.csv"
OUT = ROOT / "data" / "processed" / "llm_suppliers.csv"
SAFETY_FACTOR = 3  # thinking and output are hard to predict offline


def targets() -> list[tuple[dict, dict, str]]:
    """(row, newest report doc, report text) for each unresolved vehicle recall
    that has a 573 report. Supplier-filed recalls (E) are skipped: the filer is
    the supplier."""
    out = []
    with open(IN, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["status"] == "ok" or row["campno"][2] != "V":
                continue
            rec = cached_record(row["campno"])
            reports = reports_oldest_first(rec) if rec else []
            if not reports:
                continue
            doc = reports[-1]  # newest: most complete chronology
            out.append((row, doc, cached_report_text(doc)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--budget-usd", type=float, default=0.0)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()

    items = targets()[: a.limit] if a.limit else targets()
    est_in = sum(lx.estimate_tokens(lx.prepare(t)) for _, _, t in items)
    est_out = len(items) * 1500
    est = lx.cost_usd(est_in, est_out)
    print(f"{len(items)} reports; ~{est_in:,} input tokens; estimated ${est:.2f} "
          f"(plan for up to ${est * SAFETY_FACTOR:.2f}) with {lx.MODEL} at effort {lx.EFFORT}")
    for row, doc, text in items:
        print(f"  {row['campno']} {row['filer'][:30]:30} {doc['fileName']:28} {len(text):>7,} chars")
    if a.dry_run:
        return
    if a.budget_usd <= 0:
        sys.exit("Set --budget-usd for a real run.")

    import anthropic
    client = anthropic.Anthropic()
    spent, results = 0.0, []
    for row, doc, text in items:
        if spent >= a.budget_usd:
            print(f"Budget ${a.budget_usd:.2f} reached; stopping.")
            break
        r = lx.extract(client, row["campno"], doc["fileName"], text)
        spent += r["cost"]
        names = "; ".join(f"{s['name']} ({s['role']})" for s in r["verified"]) or "-"
        print(f"  {row['campno']}: {names}  rejected={len(r['rejected'])}  ${r['cost']:.3f}  total ${spent:.2f}", flush=True)
        results.append({"campno": row["campno"], "filer": row["filer"], "report_file": doc["fileName"],
                        "status": r["status"], "verified": json.dumps(r["verified"]),
                        "rejected": json.dumps(r["rejected"]), "notes": r["notes"], "cost_usd": f"{r['cost']:.4f}"})

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)
    print(f"wrote {OUT}; spent ${spent:.2f} on {len(results)} reports")


if __name__ == "__main__":
    main()
