"""Small client for NHTSA's public recall endpoints (no key needed).

- safetyIssues/byNhtsaId: one recall with its documents and investigations.
  This is the endpoint nhtsa.gov's own recall page uses.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

API = "https://api.nhtsa.gov"
USER_AGENT = "recall-radar (research prototype)"


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def short_id(campno: str) -> str:
    """23V334000 -> 23V334 (the form the website and document names use)."""
    return campno[:6]


def recall_record(campno: str) -> dict | None:
    """Full recall record, including associatedDocuments and investigations."""
    q = urllib.parse.urlencode({"name": "", "nhtsaId": short_id(campno)})
    data = _get_json(f"{API}/safetyIssues/byNhtsaId?{q}")
    for issue in data.get("results", []):
        for rc in issue.get("recalls", []):
            if rc.get("nhtsaCampaignNumber", "").startswith(short_id(campno)):
                return rc
    return None


def part573_reports(record: dict) -> list[dict]:
    """The Part 573 Safety Recall Report PDFs (RCLRPT-*), newest last.

    A recall can have several: the original filing plus amendments. File names
    end in a random number, so order by the record's own listing.
    """
    docs = record.get("associatedDocuments") or []
    return [d for d in docs if (d.get("fileName") or "").upper().startswith("RCLRPT-")]
