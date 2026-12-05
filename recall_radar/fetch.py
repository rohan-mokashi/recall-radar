"""Download and cache recall records and Part 573 report PDFs.

Everything is cached under data/raw/, so re-running only fetches what is missing.
One request at a time, with a short pause, to be polite to NHTSA's servers.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from .nhtsa_api import USER_AGENT, part573_reports, recall_record

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RECORDS = RAW / "records"
REPORTS = RAW / "part573"
# pdftotext: on Linux (GitHub Actions) from poppler-utils; on Windows, Git ships one.
PDFTOTEXT = (os.environ.get("PDFTOTEXT") or shutil.which("pdftotext")
             or r"C:\Program Files\Git\mingw64\bin\pdftotext.exe")
PAUSE_S = float(os.environ.get("NHTSA_PAUSE_S", "0.5"))


def cached_record(campno: str) -> dict | None:
    RECORDS.mkdir(parents=True, exist_ok=True)
    path = RECORDS / f"{campno}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    rec = recall_record(campno)
    time.sleep(PAUSE_S)
    if rec is not None:
        path.write_text(json.dumps(rec), encoding="utf-8")
    return rec


def cached_report_text(doc: dict, keep_pdf: bool = True) -> str:
    """Download one RCLRPT PDF (if needed) and return its text.

    keep_pdf=False deletes the PDF once its text is extracted (the daily agent
    keeps only the text, to save disk space)."""
    REPORTS.mkdir(parents=True, exist_ok=True)
    pdf = REPORTS / doc["fileName"]
    txt = pdf.with_suffix(".txt")
    if txt.exists():
        return txt.read_text(encoding="utf-8", errors="replace")
    if not pdf.exists():
        req = urllib.request.Request(doc["url"], headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as resp:
            pdf.write_bytes(resp.read())
        time.sleep(PAUSE_S)
    subprocess.run([PDFTOTEXT, "-layout", "-enc", "UTF-8", str(pdf), str(txt)],
                   check=False, capture_output=True)
    if not keep_pdf:
        pdf.unlink(missing_ok=True)
    return txt.read_text(encoding="utf-8", errors="replace") if txt.exists() else ""


def reports_oldest_first(record: dict) -> list[dict]:
    """573 reports ordered by when NHTSA loaded them (original filing first)."""
    return sorted(part573_reports(record), key=lambda d: d.get("loadDate") or "")
