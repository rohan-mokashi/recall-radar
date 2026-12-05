"""Use Claude to name the supplier in a Part 573 report when the form has no
"Supplier Identification" section (common in 2025+ reports).

Guard against invented answers: Claude must quote the sentence it relied on,
and we keep a supplier only if that quote appears word for word in the report.
Every call's token usage and cost is logged.
"""

from __future__ import annotations

import csv
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

MODEL = "claude-opus-5-5"
EFFORT = "low"            # simple extraction; raise only if the eval says so
MAX_TOKENS = 8000
PRICE_IN_PER_MTOK = 4.00  # claude-opus-5-5, USD
PRICE_OUT_PER_MTOK = 20.00
MAX_REPORT_CHARS = 60_000

ROOT = Path(__file__).resolve().parent.parent
USAGE_LOG = ROOT / "data" / "processed" / "claude_usage.csv"

SYSTEM = """You read US NHTSA Part 573 Safety Recall Reports and identify the \
companies that made the defective component.

Rules:
- Use only the report text you are given. Do not use outside knowledge to \
name a company the report does not name.
- For each company, copy one short verbatim quote (under 40 words) from the \
report that names it in connection with the defective component. Copy it \
exactly, including spelling and punctuation.
- role: "inflator_maker" if it made the inflator; "module_maker" if it made \
the airbag module or assembly; "other" for a plant, repairer, testing firm or \
consultant; "unknown" if the report does not say.
- If the report names no component maker, return an empty list and say so in \
notes. Carmakers and their own plants are not suppliers.
"""


class SupplierMention(BaseModel):
    name: str = Field(description="Company name as written in the report")
    role: Literal["inflator_maker", "module_maker", "other", "unknown"]
    quote: str = Field(description="Verbatim quote from the report naming the company")


class Extraction(BaseModel):
    suppliers: list[SupplierMention]
    notes: str = Field(description="One sentence on what the report says about the supplier")


def _norm(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(s.split()).lower()


def quote_found(quote: str, text: str) -> bool:
    return bool(quote.strip()) and _norm(quote) in _norm(text)


def prepare(text: str) -> str:
    """Drop the repeated page footer and trim to a safe length."""
    text = re.sub(r"The information contained in this report was submitted pursuant to 49 CFR.*", "", text)
    return text[:MAX_REPORT_CHARS]


def estimate_tokens(text: str) -> int:
    """Rough offline estimate (about 4 characters per token)."""
    return (len(SYSTEM) + len(text)) // 4 + 200


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    return input_tokens / 1e6 * PRICE_IN_PER_MTOK + output_tokens / 1e6 * PRICE_OUT_PER_MTOK


def extract(client, campno: str, report_file: str, text: str) -> dict:
    """One Claude call. Returns verified suppliers, rejected ones, and cost."""
    body = prepare(text)
    t0 = time.time()
    resp = client.messages.parse(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=SYSTEM,
        output_config={"effort": EFFORT},
        output_format=Extraction,
        messages=[{"role": "user", "content": f"Recall {campno}, report {report_file}:\n\n{body}"}],
    )
    u = resp.usage
    cost = cost_usd(u.input_tokens, u.output_tokens)
    _log_usage(campno, report_file, u.input_tokens, u.output_tokens, cost, resp.stop_reason,
               getattr(resp, "_request_id", ""), time.time() - t0)

    if resp.stop_reason != "end_turn" or resp.parsed_output is None:
        return {"status": f"stop_reason={resp.stop_reason}", "verified": [], "rejected": [], "notes": "", "cost": cost}

    verified, rejected = [], []
    for s in resp.parsed_output.suppliers:
        (verified if quote_found(s.quote, text) else rejected).append(s.model_dump())
    return {"status": "ok", "verified": verified, "rejected": rejected,
            "notes": resp.parsed_output.notes, "cost": cost}


def _log_usage(campno, report_file, tin, tout, cost, stop, request_id, secs) -> None:
    USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
    new = not USAGE_LOG.exists()
    with open(USAGE_LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_utc", "campno", "report_file", "model", "effort", "input_tokens",
                        "output_tokens", "cost_usd", "stop_reason", "request_id", "seconds"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), campno, report_file, MODEL,
                    EFFORT, tin, tout, f"{cost:.4f}", stop, request_id, f"{secs:.1f}"])
