# Recall Radar

When a car recall hits one carmaker, the faulty part often comes from a
supplier that sells to others too. Recall Radar reads NHTSA's official recall
reports, finds the supplier behind each recall, and shows which other
carmakers and models are exposed.

**Live:** https://recall-radar-virid.vercel.app

[![Recall Radar: the ARC Automotive case, with recalls by carmaker over time and quotes linked to NHTSA reports](docs/img/recall-radar.png)](https://recall-radar-virid.vercel.app)

## What it found
All 264 US airbag-inflator rupture recalls since 2013 now have a named
supplier, each cited to its NHTSA report (see `docs/backtest-inflators.md`).

Headline case: Ford's August 2017 report named ARC Automotive as the inflator
maker. GM's first ARC recall came 506 days later, and its 995,085-vehicle recall
almost six years later.

## Why it is hard
NHTSA's recall database lists the part but not the supplier. The supplier's
name sits inside each recall's PDF report (the Part 573 Safety Recall Report),
in one of three layouts NHTSA has used over the years. Recall Radar reads those
reports, cleans up name variants (Takata appears as "TK Holdings",
"T.K. Holdings", "TK Global" and more), and lines up who recalled what, when.

## How it is built
- Python (`recall_radar/`, `scripts/`) reads the NHTSA bulk file and Part 573
  PDFs, and exports one JSON file.
- A static Next.js site (`site/`) shows it. No server and no running costs.
- A supplier is never added without a citation; manual readings are kept only
  if their quote appears word for word in the report.

## Data and licence
Data: NHTSA public recall data (US). Not affiliated with NHTSA. Nothing here is
a safety determination; check your vehicle at https://www.nhtsa.gov/recalls.

Code: Apache-2.0 (see `LICENSE`).
