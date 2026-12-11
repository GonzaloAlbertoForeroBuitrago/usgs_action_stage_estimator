# V33 — Method, interpretability and decision gate

## Frozen algorithm

For station *s* use only archived NOAA-free stage evidence:

- `H27(s)`: V27 Coverage stage, whose underlying V20/V25 evidence includes recurrent high rising-limb derivatives and independent-event support.
- `H20(s)`: V31 atlas candidate with exact type `V20_stage_bin_p75_all`. This is the 75th percentile of unique supported 0.25-ft stage bins generated from V20 concentrations. The bin inventory was restricted to at least 3 joint independent events and 2 distinct water years, and deduplicated by stage bin to reduce the weight of neighboring overlapping window rows.

The final rule, fixed before any *new* tests:

```
H33 = 0.75 H27 + 0.25 H20, if both exist
H33 = H27,                 if only H27 exists
H33 = undefined,           if H27 is unavailable
```

No estimated stage is clipped, shifted, picked from multiple candidates, or calibrated using NOAA. Every station receives the same parameters.

## Research lineage and what V33 deliberately refuses to repeat

- V5/V7 changing event thresholds and adaptive widths frequently increased missing predictions or moved error tails.
- V15–V17 higher-event filtering and P90 guards required matched-station coverage and independent datum eligibility. Strong station failures could be masked by abstention and guard logic.
- V27 Coverage provided the highest established *preferred below-Action* count among the selected finalists in the 3,163 frozen strict-cohort evaluation.
- V31 signed-change atlas supplied physical diagnostics but highest-stage selection increased overestimation; maximum recurrence alone favored early rising-limb stages. V32 adaptive P75 reduced some negatives but retained 699 abstentions among 3,163 strict stations.
- V33 does not replace V27's national coverage with the lower-coverage signed-transition selector; it combines one fixed V20 stage summary with V27 and preserves V27 fallback.

## Complete archived reproducibility snapshot, strict cohort of 3,163

| Method | Valid | Missing | [−5,0) | within ±5 | below −5 | above +5 | min | max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V27 Coverage | 3,120 | 43 | 2,089 | 2,535 | 537 | 48 | −24.655 | +17.415 |
| V20 stage-bin P75 (direct) | 3,069 | 94 | 1,904 | 2,581 | 457 | 31 | −23.270 | +9.7125 |
| V31 Upper | 3,120 | 43 | 2,071 | 2,561 | 508 | 51 | −24.270 | +17.415 |
| V33 fixed 75/25 | 3,120 | 43 | 2,105 | 2,583 | 496 | 41 | −24.30875 | +13.26625 |

These were recomputed from the frozen original ZIP in this session, **not** copied from a secondary scorecard. In particular, the direct V20 stage-bin P75 counts are 1,904 preferred and 2,581 within ±5 under this exact source definition; previous conversational numbers for a differently described V20 method should not be reused.

Preferred `[-5,0)` includes exactly −5 and excludes 0; a separate strict `(-5,0)` count is also supplied. The fully acceptable interval is `[-5,+5]`.

## Genuine decision criteria (not training targets)

The candidate is **not promoted** by the R1 frozen retrospective replay alone. For an external prospectively identified evaluation cohort, require on one identical set of eligible stations:

1. At least as many estimates in `[-5,0)` as V27, without using NOAA to choose station-specific rules.
2. No more `>+5 ft` overestimates; no increase in missing predictions or invalid datum comparisons.
3. Full 1-ft error histograms and station-level recovered/regressed counts, not only an aggregated MAE.
4. Stable behavior across geographic regions and flood-year groups, including a complete physical/datum exclusion inventory.
5. No unexpected baseline regression, duplicated site IDs, missing station provenance, or evidence leakage.

If these conditions fail, preserve **V27 Coverage as the final benchmark** and archive V33 as a useful negative or inconclusive experiment.

## Scientific interpretation

NOAA Action Stage is an operational flood guidance threshold, not necessarily the true bankfull stage. A weighted average of two stage estimators is not proof of a local hydrologic dynamical peak. V33 is best described as an *empirical stage consensus proxy*, pending independent hydrogeomorphic validation.

The desired relationship `H33 < H_NOAA` cannot be guaranteed for every station without knowing the NOAA threshold, which is appropriately prohibited at prediction time.

## Audit limitations

The frozen V31 strict station cohort was established upstream; this ZIP does **not** contain the full authoritative P00 historical-reachability audit plus complete datum flags needed for new independent eligibility decisions. It compares the *existing strict cohort* unchanged. The 2026-12-03 eligibility-and-datum protocol should be applied to genuinely new reference data and the excluded/quarantined IDs reported separately before deployment. A within-cohort state-block bootstrap is descriptive sensitivity, not a prospective holdout.
