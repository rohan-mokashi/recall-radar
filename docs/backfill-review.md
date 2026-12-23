# Backfill review: supplier history for 2023–2026

On 5 December 2026 the backfill read the Part 573 report of every US vehicle
recall filed from January 2023 to early December 2026 (3,502 recalls) and
pulled out the named supplier. This note checks how complete and how accurate
that history is, and what the daily agent would have sent had it been running
over the period. Regenerate the tables with `python scripts/review_backfill.py`.

**Update, 23 December 2026:** the recalls without a supplier were read again
with an improved reader, and 65 suppliers were recovered; see section 8.
Sections 1 to 7 keep the figures from the original review.

## Summary

- **Three in four recalls name a supplier.** 2,647 of 3,502 (76%), steady at
  75–77% every year. Almost all the rest have a blank or "NR" supplier field.
- **The extraction is accurate.** 20 out of 20 randomly chosen supplier links
  appear word for word in the report's supplier section, and the 3 in-house
  flags among them were right.
- **Most named suppliers are outside companies.** 2,063 recalls (78% of those
  with a supplier) name an outside supplier; 584 name the carmaker's own plant.
  Of the 253 recalls covering 100,000 vehicles or more, 195 name an outside
  supplier.
- **Shared suppliers are common.** 804 distinct outside suppliers; 169 of them
  appear in recalls from two or more carmakers.
- **The first alert rule was too loose.** Matching on the broad NHTSA part
  area alone would have given 760 alerts (16 a month), many for unrelated
  parts. The sharper rule (section 6) gives 319 alerts over the period,
  about 7 a month, with smaller matches moved to the Monday summary.

## 1. Coverage

| Year | Recalls | Supplier named | Share |
|---|---|---|---|
| 2023 | 894 | 688 | 77% |
| 2024 | 950 | 715 | 75% |
| 2025 | 891 | 672 | 75% |
| 2026 (to early Dec) | 767 | 572 | 75% |

Coverage depends on the carmaker more than on the year. Hyundai, Kia,
Stellantis, BMW, Volkswagen and Ford name a supplier in 94–100% of recalls.
**GM names one in only 61%, Forest River in 23% and Jayco in 63%**; they
usually write "NR" (not reported). Ford, Daimler Trucks, Tesla and Volvo
often name their own plants (44–49% of their named suppliers are in-house),
which is correct but tells us nothing about other carmakers.

## 2. Accuracy check

**Supplier links (20 random rows).** All 20 suppliers appear word for word
in the "Supplier Identification" or "Component Manufacturer" section of the
cited report: for example Denso in 24V-864 (`RCLRPT-24V864-4944.PDF`), Continental
Automotive Italy in 23V-382 (`RCLRPT-23V382-5161.PDF`) and Valeo in 26V-441
(`RCLRPT-26V441-0046.pdf`). The three in-house rows (Daimler Truck North
America in 23V-299, Jaguar Land Rover in 26V-005, Toyota Motor Manufacturing
Alabama in 24V-381) are correctly flagged. No false links found.

**"No supplier" results (10 random rows).** Nine have a genuinely blank or
"NR" supplier field. One, 26V-564 (`RCLRPT-26V564-8820.pdf`, supplier LIGHT
BOY), was missed: the section is split by a page break, and the Linux copy of
`pdftotext` used on GitHub lays the page out slightly differently from the
Windows copy, which reads it correctly. So perhaps 1 in 10 of the 851 "no
supplier" recalls could be recovered by a second pass.

## 3. Name variants fixed

The review showed the same company counted under several names ("Lippert"
and "Lippert Components"; "Suburban Manufacturing" and "Airxcel – Suburban
Division"; three Cummins entities). 52 grouping rules were added to
`recall_radar/names.py`, only for clear cases of one company under several
entity names. Companies that share a first word but are separate businesses
(Sumitomo Electric and Sumitomo Rubber; the Hyundai affiliates) stay apart.
The saved history now picks up the current rules when it is loaded.

A related fix: a supplier covered by a naming rule now counts as in-house
when that same company filed the recall (Altec recalling Altec trucks). Its
in-house share went from 47% to 79%.

## 4. Suppliers shared by the most carmakers (outside suppliers only)

| Supplier | Carmakers | Recalls | Vehicles | Main part areas |
|---|---|---|---|---|
| Cummins | 27 | 53 | 66,873 | Diesel and petrol fuel systems |
| Suburban (Airxcel) | 27 | 31 | 70,342 | RV appliances |
| Lippert | 26 | 48 | 114,332 | Structure, suspension |
| Bosch | 20 | 52 | 3,748,467 | Reversing cameras, steering |
| ZF-TRW | 20 | 44 | 2,933,999 | Hydraulic brakes, air bags |
| Continental | 18 | 40 | 1,854,957 | Hydraulic brakes, electrical |
| Weldon (Akron Brass) | 18 | 24 | 3,045 | Electrical (emergency vehicles) |
| Joyson Safety Systems | 16 | 35 | 1,172,479 | Air bags, seat belts |
| Autoliv | 15 | 26 | 2,071,549 | Seat belts, air bags |
| Q'Straint | 14 | 27 | 9,939 | Wheelchair restraints, seat belts |

Two different worlds show up. Passenger-car suppliers (Bosch, ZF, Continental,
Autoliv, Joyson) reach fewer carmakers but millions of vehicles. Suppliers to
RVs, buses and fire trucks (Cummins, Lippert, Suburban, Weldon) reach dozens
of small builders but only thousands of vehicles.

## 5. Replay: what the agent would have flagged

Run over 2023–2026 in date order with the rule now in use (section 6), 678
recalls match an earlier recall of the same kind of part from the same
supplier at another carmaker. 319 of them cover 1,000 vehicles or more and
would have been sent as alerts. The largest:

| Recall | Filed | Carmaker | Supplier | Part area | Vehicles | Seen earlier at |
|---|---|---|---|---|---|---|
| 23V-652 | 2023-09-25 | Kia | Mando | Hydraulic brakes | 1,730,192 | Hyundai |
| 24V-744 | 2024-10-03 | Honda | Hitachi Astemo | Steering | 1,693,199 | Mazda |
| 25V-572 | 2025-09-03 | Ford | Magna | Reversing camera | 1,456,417 | Stellantis, Jayco, Mazda |
| 24V-653 | 2024-09-05 | Stellantis | Continental | ESC, hydraulic brakes | 1,025,432 | BMW, Ford, Honda, Mazda, Volvo |
| 23V-334 | 2023-05-10 | GM | ARC Automotive | Air bags | 995,085 | Ford |
| 26V-531 | 2026-08-13 | Stellantis | Harman | Reversing camera | 844,028 | Ford, Jayco |

The ARC Automotive alert (GM 23V-334, `RCLRPT-23V334-3594.PDF`, after Ford's
ARC inflator recall 17V-529, `RCLRPT-17V529-8684.pdf`) matches the real story
from the airbag backtest, which is a good sign.

## 6. Sharpening the alerts (7 December 2026)

The first rule alerted whenever the same supplier appeared in the same NHTSA
part area at another carmaker. Those areas are broad ("Steering",
"Electrical System"), so a Bosch tie rod at Nissan matched a Bosch steering
box at Hyundai, and Bosch alone would have triggered 41 alerts.

**New rule: same kind of part.** Two recalls from the same supplier match when
either
- their NHTSA component codes share the second level (for example both
  "STEERING: GEAR BOX", or both "AIR BAGS: AIR BAG/RESTRAINT CONTROL MODULE"), or
- they share the area and a distinctive word in the carmaker's part name
  ("Central Vision Park Assist Module" in both). General words ("module",
  "assy", "software") and the area's own words ("brake" in a brake recall)
  do not count.

When one of the two recalls gives only the area, with no second level, the
parts cannot be told apart, so the area match still counts. This keeps the
GM/Ford ARC case above, where Ford's report gives only "AIR BAGS".

Checked by hand on samples: the matches kept for Bosch are reversing-camera
displays, steering gears, brake boosters and air-bag control units at
different carmakers; the 82 dropped are different parts in the same area
(a seat-belt pretensioner against a retractor, a starter motor against
battery software). Same-area matches are still mentioned in the memo, but do
not trigger an alert on their own.

**Size threshold.** A third of the matches are for recalls of fewer than 100
vehicles (fire trucks, RVs, buses). The decision was to alert only for recalls of
1,000 vehicles or more; smaller matches are listed in the Monday summary.

| Rule | Matches 2023–2026 | Alerts a month |
|---|---|---|
| Same supplier, same area (old) | 760 | 16 |
| Same kind of part | 678 | 14 |
| Same kind of part, 1,000+ vehicles (now in use) | 319 | 7 |

## 7. Remaining limits

- **Group relationships matter.** Kia and Hyundai share suppliers (Mando,
  Mobis) because they are one group; an alert between them is less
  surprising than one between unrelated carmakers.
- **GM and Forest River are blind spots** because they rarely name suppliers.
  The narrative text sometimes names one; that is a job for the Claude step
  (with the existing rule that the quote must appear word for word).
- A few weak matches remain where NHTSA's second level is itself broad
  ("STEERING: LINKAGES" for both steering software and a tie rod).

## 8. Second reading of the blanks (23 December 2026)

The daily agent marked BMW 26V-821 (`RCLRPT-26V821-3705.pdf`, 106,405 vehicles)
as having no supplier, although the report names Visteon. Two faults in the
reader were behind misses like this, both now fixed:

- **An empty supplier block before the named one.** The form does not repeat
  its "Component Manufacturer" heading, and the reader stopped at the first block.
- **A stray recall number.** `pdftotext` can print the recall number from the
  page header at the end of a form line, which hid the line from the reader.

All 859 vehicle recalls without a supplier (including eight added by the daily
agent since the backfill) were then read again:

| | Recalls |
|---|---|
| Read again | 859 |
| Supplier recovered | 65 (8%) |
| of which outside suppliers | 46 |
| Still without a supplier | 794 |

- **All 65 are from 2025 and 2026**, when the form changed. The re-read found
  nothing new in 2023 and 2024.
- **Checked against the reports:** 66 of the 67 recovered supplier names appear
  word for word in the "Name:" field of the cited report. In the other, 26V-775
  (`RCLRPT-26V775-8219.pdf`), "BMW AG" is in the supplier section but the
  label beside it depends on the version of `pdftotext`; it is in-house either way.
- **Largest recoveries:** Denso at Toyota (25V-744, 1,024,407 vehicles),
  Visteon at Ford (25V-540, 355,656) and Autoliv at Stellantis (26V-189, 293,264).
- **Coverage is now 77%**: 2,739 of 3,537 recalls. By year: 77%, 75%, 78% and
  80% for 2023 to 2026.
- **Seven reports still have stray text in the supplier section**, but only a
  country, an address or "N", never a company name.

Names were corrected at the same time. 79 entries where a maker named itself
(Winnebago, PACCAR, Blue Bird and others) now count as in-house; Toyota
Boshoku and Toyoda Gosei now count as outside suppliers rather than as Toyota.
2,057 recalls name an outside supplier, and 171 outside suppliers appear at
two or more carmakers. Replayed over 2023 to 2026, the alert rule now gives
340 alerts, still about 7 a month.

**Known gap:** the empty-block fault could also drop a second supplier when the
first was filled in. In a sample of 60 reports already read, one was affected
(26V-687, a second Denso company). The 1,271 recalls from 2025 and 2026 that
already had a supplier have not been read again.

## Next steps

1. Done: re-check the "no supplier" recalls (section 8).
2. Done: show the history and new alerts on the website as a live feed.
3. Flag alerts between carmakers of the same group (Hyundai/Kia, VW/Audi/Porsche).
