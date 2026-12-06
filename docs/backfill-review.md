# Backfill review: supplier history for 2023–2026

On 5 December 2026 the backfill read the Part 573 report of every US vehicle
recall filed from January 2023 to early December 2026 (3,502 recalls) and
pulled out the named supplier. This note checks how complete and how accurate
that history is, and what the daily agent would have sent had it been running
over the period. Regenerate the tables with `python scripts/review_backfill.py`.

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
- **The agent would have sent about 16 alerts a month** (760 over the period),
  well within the limit of 5 a day. Some are noisy (see below).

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

Run over 2023–2026 in date order, 760 recalls would have triggered an alert
(same supplier, same NHTSA part area, another carmaker). The largest:

| Recall | Filed | Carmaker | Supplier | Part area | Vehicles | Seen earlier at |
|---|---|---|---|---|---|---|
| 24V-554 | 2024-07-24 | Tesla | Magna | Electrical, latches | 1,849,638 | Fisker, GM |
| 23V-652 | 2023-09-25 | Kia | Mando | Hydraulic brakes | 1,730,192 | Hyundai |
| 24V-744 | 2024-10-03 | Honda | Hitachi Astemo | Steering | 1,693,199 | Mazda |
| 25V-572 | 2025-09-03 | Ford | Magna | Reversing camera | 1,456,417 | Stellantis, Jayco, Mazda |
| 24V-653 | 2024-09-05 | Stellantis | Continental | ESC, hydraulic brakes | 1,025,432 | BMW, Ford, Honda, Mazda and others |
| 23V-334 | 2023-05-10 | GM | ARC Automotive | Air bags | 995,085 | Ford |

The ARC Automotive alert (GM 23V-334 after Ford's earlier ARC inflator
recall) matches the real story from the airbag backtest, which is a good sign.

## 6. What this means for the alerts

- **Volume is fine; precision needs work.** 16 alerts a month is readable,
  but the part areas NHTSA uses are broad ("Electrical System", "Steering").
  Bosch alone would have triggered 41 alerts, mostly for unrelated parts.
  Matching on the part name or part number as well as the area would cut the
  noise.
- **Group relationships matter.** Kia and Hyundai share suppliers (Mando,
  Mobis) because they are one group; an alert between them is less
  surprising than one between unrelated carmakers.
- **GM and Forest River are blind spots** because they rarely name suppliers.
  The narrative text sometimes names one; that is a job for the Claude step
  (with the existing rule that the quote must appear word for word).

## Next steps

1. Tighten "strong" exposure to need a matching part name, not just the area.
2. Re-check the 851 "no supplier" recalls with the page-break-safe reader.
3. Show the history and new alerts on the website as a live feed.
