"""Read NHTSA's bulk recall flat file (FLAT_RCL_POST_2010.txt).

The file is tab-delimited with no header row. Field names and order come
from NHTSA's field list: https://static.nhtsa.gov/odi/ffdd/rcl/RCL.txt
(last updated May 2025, 29 fields).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Iterator

FIELDS = [
    "RECORD_ID",          # 1  running sequence number
    "CAMPNO",             # 2  NHTSA recall number, e.g. 23V334000
    "MAKETXT",            # 3  vehicle/equipment make
    "MODELTXT",           # 4  model
    "YEARTXT",            # 5  model year (9999 = unknown)
    "MFGCAMPNO",          # 6  manufacturer's own campaign number
    "COMPNAME",           # 7  NHTSA component description
    "MFGNAME",            # 8  manufacturer that filed the Part 573 report
    "BGMAN",              # 9  begin date of manufacturing (YYYYMMDD)
    "ENDMAN",             # 10 end date of manufacturing
    "RCLTYPECD",          # 11 V / E / C / T (vehicle, equipment, child seat, tire)
    "POTAFF",             # 12 potential number of units affected
    "ODATE",              # 13 date owners notified
    "INFLUENCED_BY",      # 14 MFR / OVSC / ODI
    "MFGTXT",             # 15 manufacturers of recalled vehicles/equipment
    "RCDATE",             # 16 Part 573 report received date
    "DATEA",              # 17 record creation date
    "RPNO",               # 18 regulation part number
    "FMVSS",              # 19 safety standard number
    "DESC_DEFECT",        # 20 defect summary
    "CONEQUENCE_DEFECT",  # 21 consequence summary (NHTSA's spelling)
    "CORRECTIVE_ACTION",  # 22 remedy summary
    "NOTES",              # 23 recall notes
    "RCL_CMPT_ID",        # 24 id of a recalled component
    "MFR_COMP_NAME",      # 25 manufacturer-supplied component name
    "MFR_COMP_DESC",      # 26 manufacturer-supplied component description
    "MFR_COMP_PTNO",      # 27 manufacturer-supplied component part number
    "DO_NOT_DRIVE",       # 28 consumer advisory: do not drive
    "PARK_OUTSIDE",       # 29 consumer advisory: park outside
]

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "raw" / "rcl" / "FLAT_RCL_POST_2010.txt"


def iter_rows(path: Path = DEFAULT_PATH) -> Iterator[dict[str, str]]:
    """Yield one dict per row. One recall campaign spans many rows
    (one per make/model/year and recalled component)."""
    csv.field_size_limit(sys.maxsize if sys.maxsize < 2**31 else 2**31 - 1)
    with open(path, encoding="latin-1", newline="") as f:
        for raw in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if not raw:
                continue
            row = dict(zip(FIELDS, raw))
            yield row
