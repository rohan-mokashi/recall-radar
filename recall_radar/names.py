"""Normalise supplier and carmaker names found in NHTSA documents.

Reports spell the same company many ways ("Takata", "TK Holdings, Inc.",
"T.K. Holdings"). Rules here cover the big airbag suppliers and carmaker
groups; anything else falls back to a cleaned-up version of the raw name.
Unknown names are kept, never dropped, so a later step (or Claude) can
review them.
"""

from __future__ import annotations

import re

SUPPLIER_RULES = [
    # TK Holdings, TK Global and TK Services are Takata entities (TK Global
    # handled Takata's remaining inflator liabilities after the 2018 sale to Joyson).
    ("Takata", r"takata|\bt\.?\s?k\.?\s?(holding|global|services)"),
    ("Joyson Safety Systems", r"joyson"),
    ("ARC Automotive", r"\barc\b"),
    ("ZF-TRW", r"\bzf\b|\btrw\b"),
    ("Autoliv", r"autoliv"),
    ("Key Safety Systems", r"key safety"),
    ("Daicel", r"daicel"),
    ("Toyoda Gosei", r"toyoda\s*gosei"),
]

CARMAKER_RULES = [
    ("GM", r"general motors"),
    ("Ford", r"\bford\b"),
    ("FCA / Stellantis", r"chrysler|fca\b|stellantis"),
    ("Honda", r"honda"),
    ("Toyota", r"toyota"),
    ("Nissan", r"nissan"),
    ("Subaru", r"subaru"),
    ("Mazda", r"mazda"),
    ("Mitsubishi", r"mitsubishi"),
    ("BMW", r"\bbmw\b"),
    ("Mercedes-Benz / Daimler Vans", r"mercedes|daimler vans"),
    ("Daimler Trucks", r"daimler trucks"),
    ("Volkswagen Group", r"volkswagen"),
    ("Jaguar Land Rover", r"jaguar"),
    ("Volvo", r"volvo"),
    ("Hyundai", r"hyundai"),
    ("Kia", r"\bkia\b"),
    ("Tesla", r"tesla"),
    ("Ferrari", r"ferrari"),
    ("McLaren", r"mclaren"),
    ("Karma", r"karma"),
]

_SUFFIX = re.compile(r"\b(inc|llc|l\.l\.c|corp|corporation|co|company|ltd|limited|gmbh|ag|s\.a|sa|plc)\b\.?", re.I)


def _clean(name: str) -> str:
    s = _SUFFIX.sub("", name)
    s = re.sub(r"[,.()]+", " ", s)
    return " ".join(s.split()).strip() or name.strip()


def _match(name: str, rules: list[tuple[str, str]]) -> str | None:
    for canonical, pattern in rules:
        if re.search(pattern, name, re.I):
            return canonical
    return None


def supplier(name: str) -> str:
    if not name or not name.strip():
        return ""
    return _match(name, SUPPLIER_RULES) or _clean(name)


def carmaker(filer: str) -> str:
    return _match(filer, CARMAKER_RULES) or _clean(filer)


def is_supplier_filer(filer: str) -> bool:
    """True when the recall was filed by an airbag supplier itself
    (equipment recalls such as 14E-073 by Takata)."""
    return _match(filer, SUPPLIER_RULES) is not None
