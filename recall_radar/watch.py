"""The daily agent: find new recalls, read each one's Part 573 report for the
supplier, and check whether other carmakers have recalled parts from the same
supplier.

How it decides (plain rules, no Claude yet):
- A recall appears in NHTSA's bulk file about a day after it is filed; its
  Part 573 report (the PDF naming the supplier) follows 3-13 days later. So
  every new recall is checked once a day until its report appears, for up to
  WAIT_DAYS days.
- The supplier comes from the report's "Component Manufacturer" section.
  If the carmaker made the part itself, there is nothing to compare.
- Exposure = the same supplier named in another carmaker's recall in the same
  part area (the first part of NHTSA's component name, e.g. "SERVICE BRAKES,
  HYDRAULIC"). Same supplier but a different part area is listed as weaker.

State lives in data/state/ as CSV files, so every change shows up in git:
- supplier_rows.csv: one row per supplier named in a recall report.
- processed.csv: every recall the agent has looked at, and the outcome.
- alerts.csv: messages already sent (an alert is never sent twice).
"""

from __future__ import annotations

import csv
import html
import io
import json
import os
import re
import sys
import time
import urllib.request
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from . import names
from .fetch import PAUSE_S, RAW, cached_report_text
from .nhtsa_api import USER_AGENT, part573_reports, recall_record
from .nhtsa_flat import FIELDS
from .part573 import parse, unread_supplier_text

ROOT = Path(__file__).resolve().parent.parent
# RECALL_RADAR_STATE points test runs at a scratch folder, so they never mark
# recalls as done (or alerts as sent) in the real state.
STATE = Path(os.environ.get("RECALL_RADAR_STATE") or ROOT / "data" / "state")
SUPPLIER_ROWS = STATE / "supplier_rows.csv"
PROCESSED = STATE / "processed.csv"
ALERTS = STATE / "alerts.csv"
MAX_ALERTS_PER_RUN = 5    # more than this are listed in one summary message
MIN_ALERT_UNITS = 1000    # smaller recalls go into the Monday summary instead of an alert

BULK_URL = "https://static.nhtsa.gov/odi/ffdd/rcl/FLAT_RCL_POST_2010.zip"
BULK_ZIP = RAW / "rcl" / "FLAT_RCL_POST_2010.zip"

WAIT_DAYS = 45            # give up on a report this long after filing
MAX_REPORTS_TRIED = 3     # original filing plus up to two amendments
GENERIC_AREAS = {"", "UNKNOWN OR OTHER", "EQUIPMENT"}
FINAL = {"supplier", "no_supplier", "no_report"}
OWN_RECALL = "Supplier's own recall"

ROW_FIELDS = ["campno", "recall_id", "report_date", "carmaker", "filer", "models", "components",
              "parts", "units", "supplier", "supplier_key", "supplier_as_written", "country",
              "tier", "in_house", "report_file", "report_url", "source"]
PROC_FIELDS = ["campno", "report_date", "status", "first_seen", "last_checked", "resolved",
               "attempts", "report_file", "note"]
ALERT_FIELDS = ["key", "sent", "kind", "campno", "supplier", "matches"]


# ---------------------------------------------------------------- campaigns

@dataclass
class Campaign:
    campno: str
    rcl_type: str
    filer: str
    report_date: str                      # YYYYMMDD, Part 573 received
    created: str                          # YYYYMMDD, record created
    units: int = 0
    components: set[str] = field(default_factory=set)
    parts: set[str] = field(default_factory=set)
    models: dict[str, set[int]] = field(default_factory=lambda: defaultdict(set))

    def model_text(self, limit: int = 4) -> str:
        out = []
        for model, years in sorted(self.models.items()):
            ys = sorted(y for y in years if 1900 < y < 2100)
            span = (f"{ys[0]}–{ys[-1]} " if len(ys) > 1 else f"{ys[0]} ") if ys else ""
            out.append(f"{span}{model}")
        more = f" +{len(out) - limit}" if len(out) > limit else ""
        return "; ".join(out[:limit]) + more


def recall_id(campno: str) -> str:
    """26V793000 -> 26V-793."""
    return f"{campno[:3]}-{campno[3:6]}"


def iso(d: str) -> str:
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) >= 8 and d[:8].isdigit() else ""


def to_date(d: str) -> date | None:
    try:
        return datetime.strptime(d[:8], "%Y%m%d").date() if "-" not in d else date.fromisoformat(d[:10])
    except ValueError:
        return None


def nice_date(d: str) -> str:
    x = to_date(d)
    return f"{x.day} {x.strftime('%b %Y')}" if x else "date unknown"


def nhtsa_page(campno: str) -> str:
    return f"https://www.nhtsa.gov/recalls?nhtsaId={campno[:6]}"


def download_bulk(dest: Path = BULK_ZIP, max_age_hours: float = 12) -> Path:
    """Fetch NHTSA's bulk recall file (about 15 MB), at most twice a day."""
    if dest.exists() and time.time() - dest.stat().st_mtime < max_age_hours * 3600:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(BULK_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=300) as resp:
        dest.write_bytes(resp.read())
    return dest


def load_campaigns(zip_path: Path) -> dict[str, Campaign]:
    """One Campaign per recall number, merged from the file's many rows."""
    csv.field_size_limit(2**31 - 1)
    out: dict[str, Campaign] = {}
    with zipfile.ZipFile(zip_path) as z:
        member = next(n for n in z.namelist() if n.upper().endswith(".TXT"))
        with z.open(member) as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="latin-1", newline=""),
                                delimiter="\t", quoting=csv.QUOTE_NONE)
            for values in reader:
                if not values:
                    continue
                r = {k: fix_text(v) for k, v in zip(FIELDS, values)}
                c = out.get(r["CAMPNO"])
                if c is None:
                    c = out[r["CAMPNO"]] = Campaign(r["CAMPNO"], r["RCLTYPECD"], r["MFGNAME"],
                                                    r["RCDATE"], r["DATEA"])
                try:
                    c.units = max(c.units, int(r["POTAFF"] or 0))
                except ValueError:
                    pass
                if r["COMPNAME"].strip():
                    c.components.add(r["COMPNAME"].strip())
                if r["MFR_COMP_NAME"].strip():
                    c.parts.add(r["MFR_COMP_NAME"].strip())
                if r["MAKETXT"].strip():
                    model = f"{names.nice(r['MAKETXT'])} {names.nice(r['MODELTXT'])}".strip()
                    try:
                        c.models[model].add(int(r["YEARTXT"]))
                    except ValueError:
                        c.models[model]
    return out


# -------------------------------------------------------------------- state

def fix_text(s: str) -> str:
    """The bulk file is mostly Latin-1, but some entries hold UTF-8 text
    (curly quotes, dashes) that Latin-1 reading turns into 'â€™'. Re-read
    those; leave genuine Latin-1 text alone."""
    if not s or not any("\x80" <= ch <= "\xff" for ch in s):
        return s
    try:
        return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], fields: list[str], sort_keys: tuple[str, ...]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: tuple(str(r.get(k, "")) for k in sort_keys))
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


@dataclass
class State:
    rows: list[dict[str, str]]
    processed: dict[str, dict[str, str]]
    alerts: dict[str, dict[str, str]]

    @classmethod
    def load(cls) -> "State":
        rows = read_csv(SUPPLIER_ROWS)
        for r in rows:
            for k in ("parts", "models", "components", "filer"):
                r[k] = fix_text(r.get(k, ""))
        for r in rows:                     # apply today's naming rules to report-read rows
            if r.get("source") == "Part 573 report" and r.get("supplier_as_written"):
                r["supplier"] = names.supplier(r["supplier_as_written"])
                r["supplier_key"] = names.supplier_key(r["supplier_as_written"])
                r["in_house"] = "yes" if names.is_in_house(r["supplier_as_written"], r["filer"]) else ""
        return cls(rows,
                   {r["campno"]: r for r in read_csv(PROCESSED)},
                   {r["key"]: r for r in read_csv(ALERTS)})

    def save(self) -> None:
        write_csv(SUPPLIER_ROWS, self.rows, ROW_FIELDS, ("report_date", "campno", "supplier"))
        write_csv(PROCESSED, list(self.processed.values()), PROC_FIELDS, ("report_date", "campno"))
        write_csv(ALERTS, list(self.alerts.values()), ALERT_FIELDS, ("sent", "key"))


# ------------------------------------------------------------ one recall

def read_supplier(c: Campaign, keep_pdf: bool = False) -> tuple[str, list[dict], str, str]:
    """Look up one recall's Part 573 reports and extract its suppliers.

    Returns (status, supplier rows, note, report file). Status is
    'supplier', 'no_supplier' (report read, no supplier section) or
    'waiting' (no report published yet).
    """
    rec = recall_record(c.campno)          # not cached: documents appear later
    time.sleep(PAUSE_S)
    if rec is None:
        return "waiting", [], "recall not on NHTSA's site yet", ""
    reports = sorted(part573_reports(rec), key=lambda d: d.get("loadDate") or "")
    if not reports:
        return "waiting", [], "Part 573 report not published yet", ""
    for doc in reports[:MAX_REPORTS_TRIED]:
        text = cached_report_text(doc, keep_pdf=keep_pdf)
        found = [s for s in parse(text).suppliers if s.name.strip()]
        if found:
            rows = [supplier_row(c, s.name, s.country, s.tier, doc) for s in found]
            return "supplier", rows, "", doc.get("fileName", "")
    stray = unread_supplier_text(cached_report_text(reports[0], keep_pdf=keep_pdf))
    note = f"supplier section has text the rules could not read: {stray[:120]}" if stray else "supplier field left blank"
    return "no_supplier", [], note, reports[0].get("fileName", "")


def supplier_row(c: Campaign, name: str, country: str, tier: str, doc: dict) -> dict[str, str]:
    in_house = names.is_in_house(name, c.filer)
    return {
        "campno": c.campno, "recall_id": recall_id(c.campno), "report_date": iso(c.report_date),
        "carmaker": names.carmaker(c.filer), "filer": c.filer, "models": c.model_text(),
        "components": "|".join(sorted(c.components)), "parts": "|".join(sorted(c.parts))[:300],
        "units": str(c.units), "supplier": names.supplier(name), "supplier_key": names.supplier_key(name),
        "supplier_as_written": name.strip(), "country": country, "tier": tier,
        "in_house": "yes" if in_house else "", "report_file": doc.get("fileName", ""),
        "report_url": doc.get("url", ""), "source": "Part 573 report",
    }


# --------------------------------------------------------------- exposure

def areas(components: str) -> set[str]:
    """'AIR BAGS:FRONTAL|SEAT BELTS' -> {'AIR BAGS', 'SEAT BELTS'}."""
    out = {c.split(":")[0].strip().upper() for c in components.split("|")}
    return out - GENERIC_AREAS


def systems(components: str) -> set[str]:
    """First two levels of each NHTSA component code:
    'STEERING:LINKAGES:TIE ROD ASSEMBLY' -> {'STEERING:LINKAGES'}. Codes with
    only one level give nothing here."""
    out = set()
    for c in components.split("|"):
        levels = [x.strip().upper() for x in c.split(":") if x.strip()]
        if len(levels) >= 2 and levels[0] not in GENERIC_AREAS:
            out.add(f"{levels[0]}:{levels[1]}")
    return out


# Words too general to say two parts are the same one.
_GENERIC_PART_WORDS = {
    "assy", "assembly", "asm", "asy", "module", "modules", "unit", "units", "software", "control",
    "controller", "cont", "system", "systems", "kit", "part", "parts", "component", "components",
    "the", "and", "with", "for", "front", "rear", "left", "right", "lh", "rh", "upper", "lower",
    "inner", "outer", "new", "inch", "nas", "sub", "sen", "replacement", "service", "vehicle",
    "electric", "electrical", "electronic", "power", "main", "side", "center", "centre", "ctr",
}


def _stem(w: str) -> str:
    return w[:-1] if len(w) > 4 and w.endswith("s") else w


def part_words(row: dict[str, str]) -> set[str]:
    """Distinctive words in the carmaker's part names, leaving out general
    words and the words of the NHTSA area itself ('brake' in a brake recall)."""
    area_words = {_stem(w) for a in areas(row["components"]) for w in re.findall(r"[a-z]+", a.lower())}
    words = {_stem(w) for w in re.findall(r"[a-z]{3,}", row.get("parts", "").lower())}
    return {w for w in words if w not in _GENERIC_PART_WORDS and w not in area_words}


def same_part(a: dict[str, str], b: dict[str, str]) -> bool:
    """Same NHTSA sub-system, or same area and a shared distinctive part word.
    When either recall gives only the area (no sub-system), the parts cannot be
    told apart, so the same area counts: better one alert too many than a
    missed ARC-style case."""
    shared = areas(a["components"]) & areas(b["components"])
    if not shared:
        return False
    sa, sb = systems(a["components"]), systems(b["components"])
    if sa & sb:
        return True
    for area in shared:
        if not any(s.startswith(area + ":") for s in sa) or not any(s.startswith(area + ":") for s in sb):
            return True
    return bool(part_words(a) & part_words(b))


@dataclass
class Exposure:
    row: dict[str, str]
    strong: list[dict[str, str]]          # same supplier, same part, other carmakers (alert)
    weak: list[dict[str, str]]            # same supplier, other part areas
    area: list[dict[str, str]] = field(default_factory=list)  # same area, different part


def find_exposure(row: dict[str, str], history: list[dict[str, str]]) -> Exposure | None:
    if row.get("in_house") == "yes" or not row.get("supplier_key"):
        return None
    mine = areas(row["components"])
    others = [h for h in history
              if h["supplier_key"] == row["supplier_key"] and h["campno"] != row["campno"]
              and h["carmaker"] != row["carmaker"] and h.get("in_house") != "yes"]
    strong = [h for h in others if same_part(row, h)]
    area = [h for h in others if h not in strong and areas(h["components"]) & mine]
    weak = [h for h in others if h not in strong and h not in area]
    newest = lambda h: h["report_date"]  # noqa: E731
    return Exposure(row, sorted(strong, key=newest, reverse=True), sorted(weak, key=newest, reverse=True),
                    sorted(area, key=newest, reverse=True))


# ------------------------------------------------------------------ memos

def _a(url: str, text: str) -> str:
    t = html.escape(text)
    return f'<a href="{html.escape(url, quote=True)}">{t}</a>' if url else t


def memo_html(e: Exposure, limit: int = 6) -> str:
    """Telegram message (HTML). Every supplier, carmaker and date is linked to
    the NHTSA recall page or report it came from."""
    r = e.row
    part = (r["parts"].split("|")[0] or r["components"].split("|")[0]).strip()
    lines = [
        f"<b>Supplier exposure: {html.escape(r['supplier'])}</b>",
        f"New recall {_a(nhtsa_page(r['campno']), r['recall_id'])} · {html.escape(r['carmaker'])} · "
        f"filed {nice_date(r['report_date'])}",
        f"{html.escape(part)} · {int(r['units'] or 0):,} vehicles",
    ]
    if r["models"]:
        lines.append(html.escape(r["models"]))
    lines.append(f"Supplier in report: “{html.escape(r['supplier_as_written'])}” "
                 f"({_a(r['report_url'], r['report_file'])})")
    lines += ["", "<b>Same supplier, same kind of part, other carmakers:</b>"]
    for h in e.strong[:limit]:
        hp = (h["parts"].split("|")[0] or h["components"].split("|")[0]).strip()
        lines.append(f"• {html.escape(h['carmaker'])} {_a(nhtsa_page(h['campno']), h['recall_id'])} "
                     f"({nice_date(h['report_date'])}): {html.escape(hp)} · "
                     f"{_a(h['report_url'], h['report_file'] or 'report')}")
    if len(e.strong) > limit:
        lines.append(f"…and {len(e.strong) - limit} more")
    if e.area:
        cm = len({h["carmaker"] for h in e.area})
        lines.append(f"Same part area but a different part: {len(e.area)} recall{'s' if len(e.area) != 1 else ''} "
                     f"at {cm} carmaker{'s' if cm != 1 else ''}.")
    if e.weak:
        cm = len({h["carmaker"] for h in e.weak})
        lines.append(f"Also named in {len(e.weak)} recall{'s' if len(e.weak) != 1 else ''} of other parts "
                     f"at {cm} carmaker{'s' if cm != 1 else ''}.")
    lines += ["", "<i>A shared supplier is a reason to check, not proof of the same defect.</i>"]
    return "\n".join(lines)


def digest_html(state: State, start: date, end: date) -> str:
    """Weekly summary of what the agent read between start and end (inclusive)."""
    def within(d: str) -> bool:
        x = to_date(d) if d else None
        return x is not None and start <= x <= end
    resolved = [p for p in state.processed.values() if within(p.get("resolved", ""))]
    found = [p for p in resolved if p["status"] == "supplier"]
    unread = [p for p in resolved if p["status"] == "no_supplier"]
    gave_up = [p for p in resolved if p["status"] == "no_report"]
    waiting = [p for p in state.processed.values() if p["status"] == "waiting"]
    sent = [a for a in state.alerts.values() if a["kind"] == "exposure" and within(a["sent"])]
    small = [a for a in state.alerts.values() if a["kind"] == "small_exposure" and within(a["sent"])]
    by_campno = defaultdict(list)
    for r in state.rows:
        by_campno[r["campno"]].append(r)

    lines = [f"<b>Recall Radar weekly summary</b> ({nice_date(start.isoformat())} – {nice_date(end.isoformat())})",
             f"Reports read: {len(found) + len(unread)}. Supplier found: {len(found)}. "
             f"Supplier left blank: {len(unread)}. Still waiting for a report: {len(waiting)}."
             + (f" Gave up waiting: {len(gave_up)}." if gave_up else ""),
             f"Exposure alerts sent: {len(sent)}."]
    if small:
        lines += ["", f"<b>Smaller supplier matches</b> (under {MIN_ALERT_UNITS:,} vehicles, no alert sent)"]
        for a in sorted(small, key=lambda a: a["sent"])[:15]:
            r = (by_campno.get(a["campno"]) or [{}])[0]
            lines.append(f"• {_a(nhtsa_page(a['campno']), recall_id(a['campno']))} "
                         f"{html.escape(r.get('carmaker', ''))} · {html.escape(a['supplier'])} · "
                         f"{int(r.get('units') or 0):,} vehicles · same part as {html.escape(', '.join(a['matches'].split()[:3]))}")
        if len(small) > 15:
            lines.append(f"…and {len(small) - 15} more")
    if found:
        lines += ["", "<b>Suppliers named this week</b>"]
        for p in sorted(found, key=lambda p: p["report_date"], reverse=True)[:15]:
            for r in by_campno.get(p["campno"], [])[:1]:
                own = " (made in-house)" if r["in_house"] == "yes" else ""
                area = (r["components"].split("|")[0].split(":")[0] or "").title()
                lines.append(f"• {_a(nhtsa_page(r['campno']), r['recall_id'])} {html.escape(r['carmaker'])} · "
                             f"{html.escape(r['supplier'])}{own} · {html.escape(area)}")
        if len(found) > 15:
            lines.append(f"…and {len(found) - 15} more")
    if unread:
        lines += ["", "<b>Supplier left blank</b> (the carmaker may have made the part itself; worth a look)"]
        lines += [f"• {_a(nhtsa_page(p['campno']), recall_id(p['campno']))} {html.escape(p['report_file'])}"
                  for p in unread[:10]]
    return "\n".join(lines)


# ------------------------------------------------------------------ runs

Notify = Callable[[str], None]


def _mark(state: State, c: Campaign, status: str, note: str, report_file: str, today: date) -> None:
    p = state.processed.get(c.campno) or {"campno": c.campno, "report_date": iso(c.report_date),
                                           "first_seen": today.isoformat(), "attempts": "0"}
    p.update(status=status, note=note, last_checked=today.isoformat(),
             attempts=str(int(p.get("attempts") or 0) + 1), report_file=report_file or p.get("report_file", ""))
    if status in FINAL and not p.get("resolved"):
        p["resolved"] = today.isoformat()
    state.processed[c.campno] = p


def run_daily(today: date, notify: Notify, window_days: int = WAIT_DAYS,
              max_recalls: int | None = None, log=print) -> dict[str, int]:
    """Check new and waiting recalls, send exposure alerts, and on Mondays the
    weekly digest."""
    state = State.load()
    camps = load_campaigns(download_bulk())
    cutoff = today - timedelta(days=window_days)
    todo = []
    for c in camps.values():
        d = to_date(c.report_date)
        if c.rcl_type != "V" or d is None or d < cutoff or d > today:
            continue
        if state.processed.get(c.campno, {}).get("status") in FINAL:
            continue
        todo.append(c)
    # Give up on recalls that waited too long for a report.
    for p in state.processed.values():
        d = to_date(p["report_date"])
        if p["status"] == "waiting" and d is not None and d < cutoff:
            p.update(status="no_report", resolved=today.isoformat(), note=f"no report after {window_days} days")
    todo.sort(key=lambda c: (c.report_date, c.campno))
    if max_recalls is not None:
        todo = todo[:max_recalls]
    log(f"{len(todo)} recalls to check (filed since {cutoff})")

    counts = defaultdict(int)
    found: list[Exposure] = []
    for c in todo:
        try:
            status, rows, note, report_file = read_supplier(c)
        except Exception as e:  # one bad report must not stop the run
            status, rows, note, report_file = "waiting", [], f"error: {type(e).__name__}", ""
        _mark(state, c, status, note, report_file, today)
        counts[status] += 1
        for row in rows:
            e = _record_match(state, row, state.rows, today)
            state.rows.append(row)
            if e:
                found.append(e)
        log(f"  {recall_id(c.campno)} {names.carmaker(c.filer)}: {status}"
            + (f" ({', '.join(r['supplier'] for r in rows)})" if rows else f" ({note})" if note else ""))
        state.save()

    _send_alerts(found, notify, counts)

    digest_key = f"digest:{today.isoformat()}"
    if today.weekday() == 0 and digest_key not in state.alerts:
        notify(digest_html(state, today - timedelta(days=7), today - timedelta(days=1)))
        state.alerts[digest_key] = {"key": digest_key, "sent": today.isoformat(), "kind": "digest"}
        counts["digests"] += 1
    state.save()
    return dict(counts)


def _record_match(state: State, row: dict[str, str], history: list[dict[str, str]], today: date) -> Exposure | None:
    """Note a supplier match once. Returns it only if it is big enough to alert."""
    e = find_exposure(row, history)
    key = f"exposure:{row['campno']}:{row['supplier_key']}"
    if not e or not e.strong or key in state.alerts:
        return None
    small = int(row["units"] or 0) < MIN_ALERT_UNITS
    state.alerts[key] = {"key": key, "sent": today.isoformat(),
                         "kind": "small_exposure" if small else "exposure",
                         "campno": row["campno"], "supplier": row["supplier"],
                         "matches": " ".join(h["recall_id"] for h in e.strong[:20])}
    return None if small else e


def _send_alerts(found: list[Exposure], notify: Notify, counts: dict[str, int]) -> None:
    # Biggest recalls first; past the cap, one message lists the rest.
    found.sort(key=lambda e: int(e.row["units"] or 0), reverse=True)
    for e in found[:MAX_ALERTS_PER_RUN]:
        notify(memo_html(e))
        counts["alerts"] += 1
    if len(found) > MAX_ALERTS_PER_RUN:
        rest = found[MAX_ALERTS_PER_RUN:]
        lines = [f"<b>{len(rest)} more supplier exposures today</b>"]
        lines += [f"• {_a(nhtsa_page(e.row['campno']), e.row['recall_id'])} {html.escape(e.row['carmaker'])} · "
                  f"{html.escape(e.row['supplier'])} · also at "
                  f"{html.escape(', '.join(sorted({h['carmaker'] for h in e.strong})))}" for e in rest[:25]]
        notify("\n".join(lines))
        counts["alerts"] += len(rest)


def run_recheck(first_year: int, last_year: int, today: date, notify: Notify, max_minutes: float = 100,
                log=print) -> dict[str, int]:
    """Read again the reports of vehicle recalls marked 'no supplier', after the
    reading rules improve. Alerts only for recalls the daily run had handled;
    finds from the backfill just complete the history. Safe to run again."""
    state = State.load()
    camps = load_campaigns(download_bulk())
    todo = sorted((p for p in state.processed.values()
                   if p["status"] == "no_supplier" and p["campno"][2:3] == "V" and p["campno"] in camps
                   and first_year <= int(p["report_date"][:4]) <= last_year),
                  key=lambda p: (p["report_date"], p["campno"]), reverse=True)     # newest first
    log(f"{len(todo)} recalls without a supplier to read again ({first_year}–{last_year})")
    stop_at = time.time() + max_minutes * 60
    counts: dict[str, int] = defaultdict(int)
    recent: list[dict[str, str]] = []
    for i, p in enumerate(todo, 1):
        if time.time() > stop_at:
            log(f"time budget reached after {i - 1} recalls; run again to continue")
            counts["left"] = len(todo) - i + 1
            break
        c = camps[p["campno"]]
        try:
            status, rows, note, report_file = read_supplier(c)
        except Exception as e:  # leave the recall as it was
            status, rows, note, report_file = "errors", [], type(e).__name__, ""
        if status in ("supplier", "no_supplier"):
            _mark(state, c, status, "found when read again" if rows else note, report_file, today)
            state.rows.extend(rows)
            if p["resolved"] != "backfill":
                recent.extend(rows)
        counts[status] += 1
        if rows or note != "supplier field left blank":
            log(f"  {recall_id(c.campno)} {names.carmaker(c.filer)}: {status} ({', '.join(r['supplier'] for r in rows) or note})")
        if i % 25 == 0:
            state.save()
            log(f"  {i}/{len(todo)} done: {dict(counts)}")
            sys.stdout.flush()
    # Compare each recent find with earlier recalls only, as the daily run would have.
    found = [_record_match(state, r, [h for h in state.rows if h["report_date"] <= r["report_date"]], today)
             for r in recent]
    _send_alerts([e for e in found if e], notify, counts)
    state.save()
    return dict(counts)


def run_backfill(first_year: int, last_year: int, today: date, max_minutes: float = 330,
                 log=print) -> dict[str, int]:
    """Build supplier history for older vehicle recalls. Sends nothing.
    Resumable: recalls already in processed.csv are skipped, and progress is
    saved every 25 recalls."""
    state = State.load()
    camps = load_campaigns(download_bulk())
    todo = sorted((c for c in camps.values()
                   if c.rcl_type == "V" and c.report_date[:4].isdigit()
                   and first_year <= int(c.report_date[:4]) <= last_year
                   and c.campno not in state.processed),
                  key=lambda c: (c.report_date, c.campno))
    log(f"{len(todo)} recalls to backfill ({first_year}–{last_year})")
    stop_at = time.time() + max_minutes * 60
    counts = defaultdict(int)
    for i, c in enumerate(todo, 1):
        if time.time() > stop_at:
            log(f"time budget reached after {i - 1} recalls; run again to continue")
            counts["left"] = len(todo) - i + 1
            break
        try:
            status, rows, note, report_file = read_supplier(c)
        except Exception as e:
            status, rows, note, report_file = "waiting", [], f"error: {type(e).__name__}", ""
        old = to_date(c.report_date)
        if status == "waiting" and old and (today - old).days > WAIT_DAYS:
            status = "no_report"
        if status == "waiting":            # recent and not ready: leave it to the daily run
            counts["skipped_recent"] += 1
            continue
        _mark(state, c, status, note, report_file, today)
        state.processed[c.campno]["resolved"] = "backfill"   # history, not news: kept out of the digest
        state.rows.extend(rows)
        counts[status] += 1
        if i % 25 == 0:
            state.save()
            log(f"  {i}/{len(todo)} done: {dict(counts)}")
            sys.stdout.flush()
    state.save()
    return dict(counts)


def seed_from_site(site_json: Path, today: date) -> int:
    """Start the history with the airbag-inflator results already on the site
    (only rows whose supplier came from a report or a verified manual reading)."""
    state = State.load()
    data = json.loads(site_json.read_text(encoding="utf-8"))
    added = 0
    for r in data["recalls"]:
        if r["source"] not in ("Part 573 report", "Manual review", "Filed by the supplier") or not r["supplier"]:
            continue
        campno = r["campno"]
        if campno in state.processed:
            continue
        carmaker = OWN_RECALL if r["carmaker"] == OWN_RECALL else r["carmaker"]
        state.rows.append({
            "campno": campno, "recall_id": r["id"], "report_date": r["date"], "carmaker": carmaker,
            "filer": r.get("filer", ""), "models": "; ".join(r.get("models", [])[:4]),
            "components": "AIR BAGS", "parts": r.get("component", ""), "units": str(r.get("units", 0)),
            "supplier": r["supplier"], "supplier_key": names.supplier_key(r["supplier"]),
            "supplier_as_written": r.get("supplierAsWritten") or r["supplier"], "country": "",
            "tier": r.get("tier", ""), "in_house": "", "report_file": r.get("reportFile", ""),
            "report_url": r.get("reportUrl", ""), "source": r["source"],
        })
        state.processed[campno] = {"campno": campno, "report_date": r["date"], "status": "supplier",
                                   "first_seen": today.isoformat(), "last_checked": today.isoformat(),
                                   "resolved": "", "attempts": "0", "report_file": r.get("reportFile", ""),
                                   "note": "seeded from the airbag backtest"}
        added += 1
    state.save()
    return added
