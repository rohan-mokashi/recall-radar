"""Export the supplier map as one JSON file for the website.

    python scripts/export_site_data.py

Reads data/processed/*.csv, the bulk recall file (for models and years) and
the cached recall records (for report links). Writes site/data/recall-radar.json.
Every quote in a case study is checked against its report text; the export
fails if one is not found word for word.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from recall_radar import names  # noqa: E402
from recall_radar.fetch import REPORTS, cached_record  # noqa: E402
from recall_radar.llm_extract import quote_found  # noqa: E402
from recall_radar.nhtsa_flat import iter_rows  # noqa: E402

PROC = ROOT / "data" / "processed"
OUT = ROOT / "site" / "data" / "recall-radar.json"

# The bulk file is all capitals; title case suits names, except these.
KEEP_CAPS = {"GMC", "BMW", "MINI", "RAM", "FCA", "USA", "LLC", "TRW", "ZF", "ARC",
             "SRX", "XT5", "XT6", "CTS", "ATS", "MDX", "RDX", "TLX", "ILX", "NSX", "GT",
             "MKZ", "MKC", "MKX", "MKT", "UX", "NX", "RX", "GX", "LX", "ES", "IS", "GS",
             "HHR", "SSR", "SUV", "RV", "EV"}


def nice(text: str) -> str:
    """Title-case an all-capitals name but keep acronyms such as GMC and BMW."""
    return " ".join(w if w in KEEP_CAPS else w.title() for w in text.split())

INVESTIGATION_SUPPLIER = {"EA16003": "ARC Automotive", "EA15001": "Takata", "PE14016": "Takata"}

# Curated cases. Each quote must appear verbatim in the named report.
CASES = [
    {
        "id": "arc",
        "supplier": "ARC Automotive",
        "title": "ARC Automotive: a supplier named in 2017, recalls at other carmakers years later",
        "summary": (
            "Ford's August 2017 recall named ARC as the maker of an inflator that could rupture. "
            "GM's first ARC recall followed 506 days later, GM's largest (995,085 vehicles) in May 2023, "
            "and Hyundai's in May 2026."
        ),
        "caveat": (
            "A shared supplier is a reason to check, not proof of the same defect. Ford's issue was found in "
            "a lot acceptance test; GM's ruptures happened in the field."
        ),
        "quotes": [
            {"campno": "17V529000", "file": "RCLRPT-17V529-8684.pdf",
             "text": "weld flash from the inflator canister welding process at the Tier 2 inflator supplier may obstruct the gas exhaust port"},
            {"campno": "23V334000", "file": "RCLRPT-23V334-3594.PDF",
             "text": "GM is aware of two prior ruptures (allegations received: September 2, 2021 and February 18, 2022) of ARC-manufactured airbag inflators"},
            {"campno": "26V307000", "file": "RCLRPT-26V307-4656.pdf",
             "text": "These vehicles potentially contain suspect airbag inflators from certain production lots supplied by ARC Automotive, Inc."},
        ],
    },
    {
        "id": "autoliv",
        "supplier": "Autoliv",
        "title": "Autoliv head airbags: one carmaker's recall prompts another's",
        "summary": (
            "BMW contacted its head airbag supplier after another carmaker expanded its 2023 head airbag recall, "
            "learned its parts came from the same production lot, and recalled them in December 2025."
        ),
        "caveat": (
            "BMW's report does not name the other carmaker. GM's Autoliv head airbag recalls from 2023 "
            "are in the data, but the link is not confirmed by the report."
        ),
        "quotes": [
            {"campno": "25V871000", "file": "RCLRPT-25V871-6952.pdf",
             "text": "BMW contacted the head air bag supplier upon learning that another vehicle manufacturer had decided to supplement their 2023 safety recall involving head air bags"},
            {"campno": "25V871000", "file": "RCLRPT-25V871-6952.pdf",
             "text": "The supplier indicated that parts for BMW were produced within the same production lot as parts produced for the other vehicle manufacturer."},
        ],
    },
]


def short(campno: str) -> str:
    """23V334000 -> 23V-334"""
    return f"{campno[:3]}-{campno[3:6]}"


def nhtsa_page(campno: str) -> str:
    return f"https://www.nhtsa.gov/recalls?nhtsaId={campno[:6]}"


def iso(d: str) -> str:
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else ""


def report_url(campno: str, file_name: str) -> str:
    rec = cached_record(campno) or {}
    for doc in rec.get("associatedDocuments") or []:
        if doc.get("fileName") == file_name:
            return doc.get("url", "")
    return ""


def models_by_campaign(campnos: set[str]) -> dict[str, list[str]]:
    years: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for r in iter_rows():
        if r["CAMPNO"] in campnos and r["YEARTXT"].isdigit() and r["YEARTXT"] != "9999":
            years[r["CAMPNO"]][f"{nice(r['MAKETXT'])} {nice(r['MODELTXT'])}"].append(int(r["YEARTXT"]))
    out = {}
    for c, models in years.items():
        out[c] = [f"{min(y)}–{max(y)} {m}" if min(y) != max(y) else f"{y[0]} {m}"
                  for m, y in sorted(models.items())]
    return out


def main() -> None:
    with open(PROC / "inflator_recalls.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    reviews = {}
    rv_file = ROOT / "data" / "manual" / "supplier_reviews.csv"
    if rv_file.exists():
        with open(rv_file, encoding="utf-8") as f:
            reviews = {r["campno"]: r for r in csv.DictReader(f)}

    models = models_by_campaign({r["campno"] for r in rows})
    recalls = []
    for r in rows:
        filer_is_supplier = names.is_supplier_filer(r["filer"])
        raw, source, file_name = r["supplier"], "Part 573 report", r["report_file"]
        if not raw and filer_is_supplier:
            raw, source = r["filer"], "Filed by the supplier"
        if not raw and r["campno"] in reviews:
            raw, source, file_name = reviews[r["campno"]]["supplier"], "Manual review (quote checked)", reviews[r["campno"]]["report_file"]
        if not raw:
            for inv in r["investigations"].split(";"):
                if inv in INVESTIGATION_SUPPLIER:
                    raw, source = INVESTIGATION_SUPPLIER[inv], f"Linked NHTSA investigation {inv}"
                    break
        recalls.append({
            "id": short(r["campno"]),
            "campno": r["campno"],
            "date": iso(r["report_date"]),
            "carmaker": "Supplier's own recall" if filer_is_supplier else names.carmaker(r["filer"]),
            "filer": r["filer"],
            "makes": [nice(m) for m in r["makes"].split(";") if m],
            "models": models.get(r["campno"], []),
            "units": int(r["units"] or 0),
            "component": r["component"],
            "supplier": names.supplier(raw) if raw else "Unknown",
            "supplierAsWritten": raw,
            "tier": r.get("supplier_tier", ""),
            "source": source,
            "investigations": [i for i in r["investigations"].split(";") if i],
            "reportFile": file_name,
            "reportUrl": report_url(r["campno"], file_name) if file_name else "",
            "nhtsaUrl": nhtsa_page(r["campno"]),
        })
    recalls.sort(key=lambda x: x["date"])

    by_sup = defaultdict(list)
    for rc in recalls:
        by_sup[rc["supplier"]].append(rc)
    suppliers = []
    for name, rcs in by_sup.items():
        carmakers = defaultdict(list)
        for rc in rcs:
            if rc["carmaker"] != "Supplier's own recall":
                carmakers[rc["carmaker"]].append(rc)
        first_signal = rcs[0]
        exposure = []
        for cm, cm_rcs in sorted(carmakers.items(), key=lambda kv: kv[1][0]["date"]):
            first = cm_rcs[0]
            earlier = [x for x in rcs if x["date"] < first["date"] and x["carmaker"] != cm]
            lead = (date.fromisoformat(first["date"]) - date.fromisoformat(earlier[0]["date"])).days if earlier else None
            exposure.append({
                "carmaker": cm, "firstRecall": first["id"], "firstDate": first["date"],
                "recalls": len(cm_rcs), "units": sum(x["units"] for x in cm_rcs),
                "earlierSignal": earlier[0]["id"] if earlier else None,
                "earlierSignalBy": earlier[0]["carmaker"] if earlier else None,
                "leadDays": lead,
            })
        suppliers.append({
            "name": name, "recalls": len(rcs), "units": sum(x["units"] for x in rcs if x["carmaker"] != "Supplier's own recall"),
            "carmakers": len(carmakers), "firstDate": first_signal["date"], "firstRecall": first_signal["id"],
            "lastDate": rcs[-1]["date"], "exposure": exposure,
        })
    suppliers.sort(key=lambda s: (-s["carmakers"], -s["recalls"]))

    # Check every case quote against its report text.
    for case in CASES:
        for q in case["quotes"]:
            txt = (REPORTS / q["file"]).with_suffix(".txt")
            body = txt.read_text(encoding="utf-8", errors="replace") if txt.exists() else ""
            if not quote_found(q["text"], body):
                sys.exit(f"Quote not found in {q['file']}: {q['text'][:60]}...")
            q["recall"] = short(q["campno"])
            q["reportUrl"] = report_url(q["campno"], q["file"])

    data = {
        "generated": date.today().isoformat(),
        "scope": "US airbag-inflator rupture recalls reported to NHTSA, 2013–2026",
        "counts": {
            "recalls": len(recalls),
            "suppliersIdentified": sum(1 for r in recalls if r["supplier"] != "Unknown"),
            "bySource": {s: sum(1 for r in recalls if r["source"].startswith(s))
                         for s in ("Part 573 report", "Filed by the supplier", "Manual review", "Linked NHTSA investigation")},
            "reportsRead": len(list(REPORTS.glob("*.txt"))),
        },
        "cases": CASES,
        "suppliers": suppliers,
        "recalls": recalls,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB): {len(recalls)} recalls, {len(suppliers)} suppliers")
    print("counts:", data["counts"])


if __name__ == "__main__":
    main()
