# E03 national retrospective research — final stage-selection decision

**Decision date:** 2026-12-11  
**Status:** Retrospective research estimator retained; **NOT** operationally validated.  
**Chosen estimator:** `E03-V33 Conservative Consensus` with V27 fallback.  
**Frozen rule:** `H_V33 = 0.75 × H_V27-Coverage + 0.25 × H_V20-stage-bin-P75` when both are available; otherwise preserve V27. NOAA is never involved in selecting the stage. If V27 is unavailable, abstain.

## Scientific target

Estimate from USGS original rising-limb stage records a repeatedly supported hydrodynamic stage near, preferably 0–5 ft below, NOAA Action Stage **without using that reference in prediction**. Output one stage or an explicit abstention and support provenance.

## National evidence record

- 3,717 stations with archived NOAA reference status; 3,163 canonical strict evaluation stations after historical P00 event-peak coverage and datum screening.
- V27: 2,089 preferred `[-5,0)`, 2,535 in `±5`, 537 below −5, 48 above +5, 43 missing.
- V33: 2,105 preferred, 2,583 in `±5`, 496 below −5, 41 above +5, 43 missing. Min −24.30875 ft, max +13.26625 ft.
- Frozen upper-ridge R1: 2,055 preferred, 2,586 in `±5`, 482 below −5, 52 above +5, 43 missing; no national promotion.

## Why extra high-stage selection did not meet the objective

The source-only V20 audit showed 629 stations with supported regions beginning ≥5 ft above V33, including 174 of the 496 large underestimates **and** 288 already in preferred range. The final challenger therefore required independent event/year support, dual derivative rank and exposure-recurrence dominance, cross-width corroboration and bounded stage uplift. It selected 166 sites, but retrospective evaluation demonstrated a loss of 50 preferred below-Action estimates and 11 additional overestimations above +5 ft. The criterion cannot reliably distinguish stations needing an upward change from those where V33 is already adequate.

## Other experiments retained as negative evidence

- V6/V7 adaptive widths and V16 high-event filtering frequently traded sample coverage for small shifts.
- V32 adaptive P75 event filter improved the signed-transition stage estimator, but still underperformed V27/V33 nationally.
- Filtering early 25% of the rising limb preserved many original complete windows and event/year coverage but often discarded strong positive acceleration signals.
- Exact same-stage first+second recurrence yielded predictions for only 980/3,717 stations, despite 3,044 stations having independent first and second recurrence. A 1 ft grid improved coverage but was not a national substitute.
- Proximity-to-winner A–E evidence grades are not calibrated confidence scores; the E group showed strong retrospective accuracy. Do not reject E or D records on that basis.

## Deliverable and reproducibility obligations

1. Keep frozen V33 (`frozen_v33/`) and V27 provenance unchanged, together with the national source-only station outputs and evaluation tables.
2. Separate `predict` from `evaluate` in any installable package. Ensure evaluation never alters predictions.
3. Preserve original stage windows, UTC crossing times, event-weighting and independent water-year criteria; never substitute an arbitrary datum conversion.
4. Include all 3,717 development stations and documented abstentions; calculate full signed-error histograms and extrema on a common audited cohort.
5. State openly that the exact final weighted consensus was developed by studying the historical stations. External independent validation remains a future requirement and **not** a reason to continue tuning this cohort.
6. Avoid promoting the stage estimate as verified bankfull, river-channel capacity, or guaranteed early-warning lead time without independent geomorphic/operational evidence.

**Finish line:** frozen V33 wins the completed national retrospective research chapter. Archive the upper-ridge challenger as a documented failed challenge, not a promoted V34.
