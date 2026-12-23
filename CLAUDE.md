# Recall Radar

When a vehicle recall names a defective part, find the supplier behind it and
which other carmakers and models are exposed to the same supplier and part.
Output: a short, cited exposure memo.

Owner: Rohan (strategy consultant, 7 years in automotive). Explain decisions
in plain language and keep steps small.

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
- Newer (2025+) reports use a "Component Manufacturer / Tier of Supplier /
  Name:" layout (handled); a few name the supplier only in the chronology.
- `data/manual/supplier_reviews.csv`: suppliers read by hand; each row's quote
  must appear verbatim in the report or `analyse` drops it.
- `scripts/export_site_data.py`: writes `site/data/recall-radar.json`; fails
  if a case-study quote is not found word for word in its report.
- `site/`: Next.js static site (`npm run build` → `site/out/`). Live at
  https://recall-radar-virid.vercel.app (Vercel Hobby, project `recall-radar`).
  Deploy: copy `site/out` to a folder named `recall-radar`, then
  `npx.cmd vercel deploy <folder> --prod --yes` (use `npx.cmd`: PowerShell
  blocks `npx.ps1` on this machine).
- Daily agent: `recall_radar/watch.py` (logic), `recall_radar/notify.py`
  (Telegram), `scripts/agent.py` (`seed`, `daily [--dry-run]`, `backfill Y1 Y2`,
  `recheck Y1 Y2` = read "no supplier" reports again after a rule fix, `recheck.yml`).
  Runs on GitHub Actions: `.github/workflows/daily.yml` (11:30 UTC) and
  `backfill.yml` (manual). State in `data/state/*.csv`, committed by the
  workflows. Exposure = same supplier, same kind of part (same NHTSA
  sub-system, or same area plus a shared part-name word; area only if a
  recall gives no sub-system), other carmaker. Alerts only for 1,000+
  vehicles (smaller ones in the Monday digest); max 5 alerts per run. Secrets: `TELEGRAM_BOT_TOKEN`,
  `TELEGRAM_CHAT_ID` (set by Rohan with `gh secret set`, never in chat).
  Alerts use a dedicated Recall Radar bot, not the Aragorn/Hermes bot: never
  copy the token from Hermes's `.env`. Test with the `telegram-test.yml` workflow.
  Local test runs must set `RECALL_RADAR_STATE` to a scratch folder.
  Each run also writes `data/state/feed.json` (`recall_radar/feed.py`); the
  site's "Live supplier watch" loads it from raw.githubusercontent.com, with
  `site/data/feed.json` as the built-in fallback (`agent.py feed --site`).
  `scripts/review_backfill.py` checks coverage, shared suppliers and replayed
  alerts; findings in `docs/backfill-review.md`.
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
Python 3.12+ in `.venv` (made with `uv venv`; deps in `pyproject.toml`).
Tests: `.venv\Scripts\python.exe tests\test_part573.py` (and `test_llm_guard.py`)
with the repo on `PYTHONPATH`.
Claude step: `scripts/llm_suppliers.py --dry-run` first; a real run needs
`--budget-usd`. Every call is logged to `data/processed/claude_usage.csv`.
Claude may only add a supplier whose quote appears verbatim in the report.
