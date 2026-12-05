"""Pull structured fields out of the text of a Part 573 Safety Recall Report.

Text comes from `pdftotext -layout`. The report is a fixed NHTSA form, so the
supplier block is found with plain text rules; no model call is needed here.

Example block (recall 23V-334):

    Supplier Identification :

     Component Manufacturer
          Name : ARC Automotive Inc.

       Address : 1729 Midpark Rd D.
                     Knoxville Tennessee 37921

       Country : United States
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Supplier:
    name: str
    address: str = ""
    country: str = ""
    tier: str = ""  # "Tier 1" / "Tier 2" when the form says (2025+ layout)


@dataclass
class Part573:
    recall_no: str = ""
    manufacturer: str = ""
    suppliers: list[Supplier] = field(default_factory=list)
    chronology: str = ""


_SECTION_END = re.compile(r"^\s*(Chronology|Description of Remedy|Recall Schedule)\s*:", re.M)


def _block(text: str, start_label: str) -> str:
    m = re.search(rf"^\s*{start_label}\s*:", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    end = _SECTION_END.search(rest)
    return rest[: end.start()] if end else rest


_BLANK = {"", "NR", "N/A", "NA"}


def _layout_2015(text: str) -> list[Supplier]:
    """2015-2024 form: 'Supplier Identification :' then 'Component Manufacturer'
    with 'Name :', 'Address :', 'Country :' lines."""
    found = []
    for chunk in re.split(r"Component Manufacturer", _block(text, "Supplier Identification"))[1:]:
        name = re.search(r"Name\s*:[ \t]*(\S.*)", chunk)
        addr = re.search(r"Address\s*:\s*(.+?)(?=\n\s*Country\s*:|\Z)", chunk, re.S)
        country = re.search(r"Country\s*:[ \t]*(\S.*)", chunk)
        if name and name.group(1).strip() not in _BLANK:
            found.append(Supplier(
                name=name.group(1).strip(),
                address=" ".join(addr.group(1).split()) if addr else "",
                country=country.group(1).strip() if country else "",
            ))
    return found


_LAYOUT_2025 = re.compile(
    r"^\s*Component Manufacturer\s*\n"
    r"(?P<fields>(?:\s*(?:Tier of Supplier|Supplier Type)\s*:[^\n]*\n)*)"
    r"\s*Name\s*:[ \t]*(?P<name>[^\n]*)",
    re.M,
)


def _layout_2025(text: str) -> list[Supplier]:
    """2025+ form: 'Component Manufacturer' then optional 'Tier of Supplier:'
    and 'Supplier Type:' lines, then 'Name: X' (sometimes left blank)."""
    found = []
    for m in _LAYOUT_2025.finditer(text):
        name = m.group("name").strip()
        if name in _BLANK or name.lower().startswith("component name"):
            continue
        tier = re.search(r"Tier of Supplier\s*:[ \t]*(\S[^\n]*)", m.group("fields"))
        found.append(Supplier(name=name, tier=tier.group(1).strip() if tier else ""))
    return found


def _layout_inline(text: str) -> list[Supplier]:
    """Some filings write 'Component Manufacturer: TK Holdings, Inc. • Address: ...'
    on one (wrapped) line. Keep each distinct name once."""
    names: list[str] = []
    for m in re.finditer(r"Component Manufacturer\s*:\s*(.+?)\s*(?:•|Address\s*:|\n\s*\n)", text, re.S):
        name = " ".join(m.group(1).split())
        if name not in _BLANK and name not in names:
            names.append(name)
    return [Supplier(name=n) for n in names]


# Page footer and header lines. When the supplier section spans two pages they
# sit between "Component Manufacturer" and "Name:", and must go first.
_PAGE_LINES = re.compile(
    r"^.*(submitted pursuant to 49 CFR|Part 573 Safety Recall Report\s+Page \d+ of \d+).*\n"
    r"|^\s*\d{2}[VECT]\d{3}\s*\n",
    re.M,
)


def without_page_breaks(text: str) -> str:
    return _PAGE_LINES.sub("", text.replace("\f", "\n"))


def parse(text: str) -> Part573:
    out = Part573()
    text = without_page_breaks(text)
    m = re.search(r"NHTSA Recall No\.\s*:\s*(\S+)", text)
    out.recall_no = m.group(1) if m else ""
    m = re.search(r"Manufacturer Name\s*:\s*(.+)", text)
    out.manufacturer = m.group(1).strip() if m else ""

    out.suppliers = _layout_2015(text) or _layout_2025(text) or _layout_inline(text)

    chron = re.search(r"^\s*Chronology\s*:(.+?)(?=^\s*Description of Remedy\s*:|\Z)", text, re.M | re.S)
    if chron:
        lines = [ln for ln in chron.group(1).splitlines()
                 if "submitted pursuant to 49 CFR" not in ln and not ln.strip().startswith("Part 573 Safety Recall Report")]
        out.chronology = " ".join(" ".join(lines).split())
    return out
