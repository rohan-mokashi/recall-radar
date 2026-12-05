# Backtest 1: airbag-inflator rupture recalls (5 Dec 2026)

**Question:** if Recall Radar had existed, how early would a carmaker have
seen a public warning that its airbag supplier's inflators had already ruptured
in another carmaker's vehicles?

**Method**
- Selected 264 US recalls since 2010 whose component or text is an airbag
  inflator and whose text mentions rupture, explosion or metal fragments
  (bulk file `FLAT_RCL_POST_2010`).
- For each, fetched the recall record and up to 3 Part 573 reports (oldest
  first) from NHTSA: 290 PDFs, 62 MB, cached in `data/raw/part573/`.
- Supplier taken from the report's supplier section (three NHTSA layouts:
  2015–24 "Supplier Identification", 2025+ "Component Manufacturer / Tier of
  Supplier", and an inline form). If the supplier filed the recall itself, the
  filer. Otherwise a manual reading whose quote is checked word for word against
  the report (`data/manual/supplier_reviews.csv`), and last a supplier-specific
  NHTSA investigation (EA16003 = ARC; EA15001, PE14016 = Takata).
- For each supplier and carmaker, compared the carmaker's first recall
  naming that supplier with the earliest earlier public recall naming the same
  supplier at a different carmaker (or by the supplier itself).
- Code: `scripts/inflator_backtest.py fetch` then `analyse`.
  Output: `data/processed/inflator_recalls.csv`, `backtest_by_carmaker.csv`.

**Coverage**
- Supplier found for all 264 recalls: 234 from the report's supplier section,
  28 filed by the supplier itself, 1 by manual review (18V-188, Takata, quote
  verified), 1 via investigation. 293 reports read.
- First pass (before the 2025+ layout was handled) found 250; most of the 14
  misses were 2025–26 reports using the newer "Component Manufacturer" layout.

## Headline: ARC Automotive
| Carmaker | First recall naming ARC | Earlier public signal | Lead time |
|---|---|---|---|
| Ford | 28 Aug 2017, 17V-529 (650 vehicles) | none (first) | – |
| GM | 16 Jan 2019, 19V-019 | Ford 17V-529 | 506 days |
| Hyundai | 14 May 2026, 26V-307 | Ford 17V-529 | 3,181 days |

- Ford's report (RCLRPT-17V529-8684) names "ARC", Knoxville, as the component
  manufacturer, and gives the cause as weld flash from the inflator canister
  welding process at the tier-2 inflator supplier, obstructing the gas exit
  port. It was public from August 2017.
- GM's large recall, 23V-334 (995,085 vehicles, May 2023), came almost six
  years after Ford's report. GM filed again in May 2026 (26V-329, 5,014
  vehicles). ARC: 8 recalls in all.
- Hyundai's own chronology says it received ARC's files under EA16-003 in
  September 2023 and began investigating; its recall followed in May 2026.

**Caveat:** a matching supplier is a signal to investigate, not proof of the
same defect. Ford's case was one production issue found in a lot test; GM's
ruptures were in the field. Whether the root causes match needs an engineer's
reading of both files. Recall Radar should say "exposure to check", never
"you will have a recall".

## Other suppliers
- **Takata:** 220 recalls, 18 carmakers, every one preceded by an earlier
  public signal. Not a meaningful test: from 2015 the recalls were coordinated
  by NHTSA and Takata announced them itself.
- **Takata:** 225 recalls in the final count.
- **Autoliv:** 8 recalls, 3 carmakers (Volvo 21V-766 first, Sep 2021; GM
  23V-674 720 days later; BMW 24V-288 937 days later). Second case: BMW's
  25V-871 report says it contacted its head airbag supplier after another
  carmaker expanded its 2023 head airbag recall, and learned its parts came
  from the same production lot (RCLRPT-25V871-6952). The other carmaker is not
  named; GM's Autoliv recalls fit but the link is not confirmed.
- **ZF-TRW:** 2 recalls (Volkswagen 2018, Volvo 2020).
- **Joyson Safety Systems:** 15 recalls, 3 carmakers (GM 21V-504 first, Jul
  2021; FCA / Stellantis 42 days later; Volkswagen Group 391 days later).
- Some "suppliers" in reports are not inflator makers (ADESA Lexington,
  Volkswagen de México, Daimler Vans, New Leaf): repairers, plants or
  upfitters. A later step should classify supplier roles.

## Limits
- US data only. A supplier's other customers show up only after they file a
  recall or join an investigation; this is not a full supply map.
- Tier 1 vs tier 2: reports sometimes name the airbag module maker, sometimes
  the inflator maker. The ARC inflator sits inside other companies' modules.
- Dates are the Part 573 received dates (`RCDATE`); public posting is usually
  within days.

## Published
Results are on the website (`site/`, data from `scripts/export_site_data.py`),
live at https://recall-radar-virid.vercel.app.

## Next
1. Classify supplier role (inflator maker, module maker, repairer, plant).
2. Extend beyond airbag inflators to other components.
3. Turn one case into the first exposure memo: "ARC named in Ford 17V-529:
   who else is exposed?"
