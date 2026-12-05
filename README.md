# Recall Radar

When a car recall hits one carmaker, the faulty part often comes from a
supplier that sells to others too. Recall Radar reads NHTSA's official recall
reports, finds the supplier behind each recall, and shows which other
carmakers and models are exposed.

Live: https://recall-radar-virid.vercel.app

Status: airbag-inflator rupture recalls done. All 264 US recalls since 2013 have
a supplier, each cited to its NHTSA report (see `docs/backtest-inflators.md`).
Headline case: ARC Automotive was named in Ford's 2017 report, 506 days before
GM's first ARC recall and almost six years before GM's 995,085-vehicle recall.

How it is built:
- Python (`recall_radar/`, `scripts/`) reads the NHTSA bulk file and Part 573
  PDFs, and exports one JSON file.
- A static Next.js site (`site/`) shows it; no server and no running costs.

Data: NHTSA public recall data (US). Not affiliated with NHTSA.
