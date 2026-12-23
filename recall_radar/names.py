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
    ("Toyoda Gosei", r"toyo[dt]a\s*gosei"),
]

# Other large parts suppliers, for recalls of any component (the daily agent).
# Kept narrow on purpose: a wrong merge would invent an exposure link.
GENERAL_SUPPLIER_RULES = [
    ("Toyota Boshoku", r"toyota boshoku"),          # separate listed supplier, not Toyota itself
    ("Hyundai Mobis", r"\bmobis\b"),
    ("Mitsubishi Electric", r"mitsubishi electric"),
    ("Bosch", r"\bbosch\b"),
    ("Continental", r"\bcontinental\b(?!\s+structural)"),
    ("Denso", r"\bdenso\b"),
    ("Aisin", r"\baisin\b"),
    ("Magna", r"\bmagna\b"),
    ("Lear", r"\blear\b"),
    ("Aptiv", r"\baptiv\b"),
    ("Valeo", r"\bvaleo\b"),
    ("Hitachi Astemo", r"\bastemo\b|hitachi automotive"),
    ("Brembo", r"\bbrembo\b"),
    ("Akebono", r"\bakebono\b"),
    ("Yazaki", r"\byazaki\b"),
    ("Sumitomo Electric", r"sumitomo (electric|wiring)"),
    ("LG Energy Solution", r"\blg\s*(energy|chem)"),
    ("LG Electronics", r"\blg\s*electronics"),
    ("Samsung SDI", r"samsung\s*sdi"),
    ("Panasonic", r"\bpanasonic\b"),
    ("Gentex", r"\bgentex\b"),
    ("Harman", r"\bharman\b"),
    ("Visteon", r"\bvisteon\b"),
    ("Adient", r"\badient\b"),
    ("Forvia / Faurecia", r"\bfaurecia\b|\bforvia\b"),
    ("Hella", r"\bhella\b"),
    ("Marelli", r"\bmarelli\b|calsonic"),
    ("Koito", r"\bkoito\b"),
    ("Stanley Electric", r"stanley electric"),
    ("BorgWarner", r"borg\s*warner"),
    ("Dana", r"\bdana\b"),
    ("American Axle", r"american axle"),
    ("Nexteer", r"\bnexteer\b"),
    ("JTEKT", r"\bjtekt\b"),
    ("Schaeffler", r"\bschaeffler\b"),
    ("Tenneco", r"\btenneco\b"),
    ("Mahle", r"\bmahle\b"),
    ("Bridgestone", r"\bbridgestone\b|\bfirestone\b"),
    ("Goodyear", r"\bgoodyear\b"),
    ("Michelin", r"\bmichelin\b"),
    ("Webasto", r"\bwebasto\b"),
    ("Mando", r"\bmando\b"),
    ("Nidec", r"\bnidec\b"),
    # Added after the 2023–2026 backfill review: one company, several entity names.
    ("Meritor", r"\bmeritor\b"),                 # before Cummins: "Meritor (Cummins)" stays Meritor
    ("Cummins", r"\bcummins\b"),
    ("Lippert", r"\blippert\b"),
    ("Suburban (Airxcel)", r"\bsuburban\b"),
    ("Bendix", r"\bbendix\b"),
    ("Weldon (Akron Brass)", r"\bweldon\b"),
    ("Aumovio", r"\ba?umovio\b"),          # 26V-422 has it misspelt "UMOVIO"
    ("Vitesco Technologies", r"\bvitesco\b"),
    ("Yanfeng", r"\byanfeng\b"),
    ("OP Mobility (Plastic Omnium)", r"plastic\s*omnium|\bop mobility\b"),
    ("Leoni", r"\bleoni\b"),
    ("Kromberg & Schubert", r"\bkromberg\b"),
    ("Martinrea", r"\bmartinrea\b"),
    ("Nemak", r"\bnemak\b"),
    ("Grote", r"\bgrote\b"),
    ("Dexter", r"\bdexter\b"),
    ("Hendrickson", r"\bhendrickson\b"),
    ("Kostal", r"\bkostal\b"),
    ("Cooper Standard", r"cooper[\s-]*standard"),
    ("Altec", r"\baltec\b"),
    ("Alps Alpine", r"\balps\b"),
    ("Ametek", r"\bametek\b"),
    ("Brose", r"\bbrose\b"),
    ("Hyundam", r"\bhyundam\b"),
    ("Dicor", r"\bdicor\b"),
    ("Orscheln", r"\borscheln\b"),
    ("Sensata", r"\bsensata\b"),
    ("Spheros", r"\bspheros\b"),
    ("Thyssenkrupp", r"thyssen\s*krupp"),
    ("Trico", r"\btrico\b"),
    ("Recaro", r"\brecaro\b"),
    ("Saga Tekkosho", r"saga tekk?o"),
    ("Reyco Granning", r"\breyco\b"),
    ("Samsong", r"\bsamsong\b"),
    ("Sanoh", r"\bsanoh\b"),
    ("Keumgang", r"\bkeumgang\b"),
    ("Ricon", r"\bricon\b"),
    ("Usui", r"\busui\b"),
    ("Freudenberg", r"\bfreudenberg\b"),
    ("Pilkington", r"\bpilkington\b"),
    ("Saint-Gobain", r"saint[\s-]*gobain"),
    ("Seoyon E-Hwa", r"\bseoyon\b"),
    ("Yorozu", r"\byorozu\b"),
    ("Vitro", r"\bvitro\b"),
    ("Ficosa", r"\bficosa\b"),
    ("Minth", r"\bminth\b"),
    ("Patrick Industries", r"\bpatrick (industries|distribution)\b"),
    ("Wiley Metal", r"wiley metal"),
    ("Rock Run", r"\brock run\b"),
    ("Kodiak Controls", r"kodiak controls"),
    ("Asia Pacific Light Alloy", r"asia pacific light alloy"),
    ("Merit Automotive Electronics", r"merit automotive"),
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
    ("Daimler Trucks", r"daimler trucks?\b"),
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
    return _match(name, SUPPLIER_RULES) or _match(name, GENERAL_SUPPLIER_RULES) or _clean(name)


# Words that name a region or legal form rather than the company, removed
# before comparing names ("Robert Bosch LLC" and "Bosch North America").
_REGION = re.compile(
    r"\b(north american?|of america|americas?|usa|u\s?s\s?a|us|mexico|de mexico|s\s?de\s?r\s?l(\s?de\s?c\s?v)?|"
    r"s\s?a\s?de\s?c\s?v|de\s?c\s?v|international|group|holdings?)\b", re.I)


def supplier_key(name: str) -> str:
    """Lower-case key for grouping one supplier's recalls across reports."""
    canonical = supplier(name)
    if not canonical:
        return ""
    if _match(name, SUPPLIER_RULES) or _match(name, GENERAL_SUPPLIER_RULES):
        return canonical.lower()
    s = _REGION.sub(" ", canonical.lower())
    s = re.sub(r"[^a-z0-9& ]+", " ", s)
    return " ".join(s.split()) or canonical.lower()


# Makers whose own companies and plants are named in many ways. When the filer
# and the "supplier" both start with the same one, the part was made in-house.
OWN_BRANDS = re.compile(
    r"^(aston martin|blue bird|e-one|interstate group|kawasaki|ktm|livewire|mac trailer|mack\b|mcneilus|"
    r"midwest fire|nexus rv|oshkosh|paccar|polestar|porsche|prevost|rev r|tiffin|trail king|"
    r"triumph motorcycles|wabash|winnebago|zeekr)", re.I)


def is_in_house(supplier_name: str, filer: str) -> bool:
    """True when the 'supplier' is the carmaker itself (its own plant or
    division), which says nothing about other carmakers' exposure."""
    if not supplier_name:
        return False
    ours, theirs = OWN_BRANDS.match(filer.strip()), OWN_BRANDS.match(supplier_name.strip())
    if ours and theirs and ours.group(1).lower() == theirs.group(1).lower():
        return True
    named = _match(supplier_name, SUPPLIER_RULES) or _match(supplier_name, GENERAL_SUPPLIER_RULES)
    if named:                       # a known supplier: in-house only if it also filed the recall
        return named == (_match(filer, SUPPLIER_RULES) or _match(filer, GENERAL_SUPPLIER_RULES))
    own = _match(supplier_name, CARMAKER_RULES)
    if own is not None and own == _match(filer, CARMAKER_RULES):
        return True
    return bool(supplier_key(supplier_name)) and supplier_key(supplier_name) == supplier_key(filer)


def carmaker(filer: str) -> str:
    return _match(filer, CARMAKER_RULES) or _clean(filer)


# The bulk file is all capitals; title case suits names, except these.
KEEP_CAPS = {"GMC", "BMW", "MINI", "RAM", "FCA", "USA", "LLC", "TRW", "ZF", "ARC",
             "SRX", "XT5", "XT6", "CTS", "ATS", "MDX", "RDX", "TLX", "ILX", "NSX", "GT",
             "MKZ", "MKC", "MKX", "MKT", "UX", "NX", "RX", "GX", "LX", "ES", "IS", "GS",
             "HHR", "SSR", "SUV", "RV", "EV"}


def nice(text: str) -> str:
    """Title-case an all-capitals name but keep acronyms such as GMC and BMW."""
    return " ".join(w if w in KEEP_CAPS else w.title() for w in text.split())


def is_supplier_filer(filer: str) -> bool:
    """True when the recall was filed by an airbag supplier itself
    (equipment recalls such as 14E-073 by Takata)."""
    return _match(filer, SUPPLIER_RULES) is not None
