# Recall Radar

When a vehicle recall names a defective part, find the supplier behind it and
which other carmakers and models are exposed to the same supplier and part.
Output: a short, cited exposure memo.

Owner: Rohan (strategy consultant, 7 years in automotive). He is learning to
build; explain decisions in plain language and keep steps small.

## Data sources (all public, US only, no key)
- Bulk recalls: `https://static.nhtsa.gov/odi/ffdd/rcl/FLAT_RCL_POST_2010.zip`
  (tab-separated, no header, 29 fields; field list in `recall_radar/nhtsa_flat.py`).
  Refreshed daily. Has part names and part numbers, **not** supplier names.
- Recall documents: `https://api.nhtsa.gov/safetyIssues/byNhtsaId?name=&nhtsaId=23V334`
  returns `associatedDocuments` (PDF links) and `investigations` (e.g. EA16003).
- Part 573 Safety Recall Report PDFs (`RCLRPT-*.PDF`) hold the supplier under
  "Supplier Identification", plus a chronology. Extract with
  `pdftotext -layout -enc UTF-8` (Git ships it at `C:\Program Files\Git\mingw64\bin\pdftotext.exe`).
- Complaints: `https://api.nhtsa.gov/complaints/complaintsByVehicle?make=&model=&modelYear=`.
  Noisy; a secondary signal only.

## Layout
- `recall_radar/nhtsa_flat.py`: read the bulk file.
- `recall_radar/nhtsa_api.py`: recall record + document list.
- `recall_radar/part573.py`: parse supplier and chronology from report text.
- `recall_radar/fetch.py`: cached download of records and 573 PDFs.
- `recall_radar/names.py`: normalise supplier and carmaker names.
- `scripts/inflator_backtest.py`: backtest on airbag-inflator recalls
  (`fetch`, then `analyse`); results in `docs/backtest-inflators.md`.
- `tests/`: tests with real report text in `tests/fixtures/`.
- Newer (2025+) reports often omit "Supplier Identification" and name the
  supplier only in the chronology; text rules miss these.
- `data/raw/`: downloads; git-ignored, re-creatable.
- `docs/`: findings and decisions.

## Rules
- Never invent a supplier link. Every supplier, carmaker and date in a memo
  must cite a NHTSA document (recall number + file name).
- Prefer plain text rules for the fixed NHTSA form; use Claude for matching
  supplier name variants, reading irregular reports and writing the memo.
- Track cost per memo from the first Claude call; set a budget before any batch run.
- Ask before bulk downloads (hundreds of PDFs). Be polite to NHTSA servers:
  one request at a time, cache everything under `data/raw/`.
- No API keys in the repo. Credentials come from `ant auth login` or env vars.
- British spelling in user-facing text.

## Run
Python 3.12+. Tests: `python tests/test_part573.py` with the repo on `PYTHONPATH`.
