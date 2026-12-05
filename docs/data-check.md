# Data check (5 Dec 2026)

Question: does public data let us link a recall to its supplier, and that
supplier to other carmakers?

## Findings
1. **NHTSA recall API** works without a key. It gives carmaker, models, years,
   component, units affected and linked investigation numbers. No supplier.
2. **Bulk recall file** (`FLAT_RCL_POST_2010.zip`, 14.5 MB zipped, 300 MB
   unzipped): 249,041 rows, 15,466 recall campaigns. `MFR_COMP_NAME` is the
   part name (e.g. "AIRBAG ASM-STRG WHL"), not the supplier. Part numbers are
   filled for about 70% of rows.
3. **Supplier names live only in the Part 573 PDFs.** Recall 23V-334 (GM,
   995,085 vehicles) lists "Supplier Identification: ARC Automotive Inc.,
   Knoxville, Tennessee, United States".
4. Of 264 airbag-inflator rupture recalls since 2010, **none** name ARC in the
   bulk text, and only 46 name Takata/ZF-TRW. Supplier identity cannot be
   recovered from structured data alone. This is the gap Recall Radar fills.
5. **Chronology** in the 573 report gives timing: GM had rupture claims in
   Sep 2021 and Feb 2022 (recalls 21V-782, 22V-246 on specific lots), then
   expanded to all "MC" variant inflators in May 2023 (23V-334).
6. **Investigations** link recalls across carmakers: 21V-782 → EA16003 (ARC),
   16V-071 (BMW) → EA15001 (Takata).
7. **Complaints**: 2015 Chevrolet Traverse has 315 complaints, 164 about air
   bags; most were filed after the recall ("parts not available"). Weak as an
   early signal.

## Limits
- US market only.
- A supplier's other customers appear only once they file a recall or are
  named in an investigation. Not a full supply map.

## Next
Backtest: for the 264 inflator-rupture recalls, fetch the latest 573 report,
extract suppliers, and check whether a supplier graph built only from data
available at each date would have flagged later recalls at other carmakers.
Needs about 264 PDF downloads (~60 MB); ask first.
