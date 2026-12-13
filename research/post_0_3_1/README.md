# Post-0.3.1 research workspace (review branch only)

This directory organizes reproducibility instructions for **statistical/hydrological** Action Stage research completed after publication of estimator **0.3.1**. It is **not** installed Python source, a new package release, a machine-learning workflow, a replacement of the published `rising_limbs.py` code, or a bankfull field verification.

The comprehensive findings and chronological national scoring are documented at [docs/research/POST_0_3_1_FINDINGS_2026_12_13.md](../../docs/research/POST_0_3_1_FINDINGS_2026_12_13.md). The formatted 10-page Word version and evidence bundle can be uploaded separately to the ChatGPT project.

## Source and output boundaries

- **Blind inputs:** checksummed original `usgs-stage-peaks==0.3.1` processed rising-limb events; stage observations and UTC timestamps; relevant statistical moments; positive and signed derivative profiles. Event height is a gage stage in feet.
- **Blind output:** one height or abstention per `(state, string-USGS-site-ID)` plus a descriptive A/B/C/D temporal evidence grade. No Action Stage, NOAA label, prior candidate height, previous error, or reference-site correction enters inference.
- **Separate evaluation:** only after blind output is sealed, compare `candidate − Action Stage` against the previously screened 3,163-station development cohort.
- **Chronological gate:** for 2019–2022 historical estimation, compute the eligible events, P80 membership and cap4 from these years **alone**. The 2023–2026 Parquet rows remain unread until the historical estimates and code/source hashes are frozen.
- **Data placement:** preserve original station Parquet under the user's `~/Documents/usgs_mrms_research/outputs`, and all large experiments and ZIP archives under `~/Documents/usgs_mrms_research/tmp_work`, **outside** this Git checkout. Do not commit Action Stage reference ledgers, raw station data or local installation environments.

## Completed quality gates

1. H0–H3: 3,163/3,163 native 0.3.1 stations, 12,652 saved heights, **zero** differences from the original source replay.
2. R2-B: five native-Parquet signed-derivative stations; all 25 physical candidate and grade comparisons agree with sealed research. Physics does **not** prove bankfull.
3. R2-A: 12 local integrity tests passed; upper ridge/shoulder did not outperform H0.
4. R2-B: 10 local integrity tests passed; observed fixed-height slowdowns did worse than storm-relative control.
5. R2-C: 12 local integrity tests passed; year-balanced stage shifts did not exceed H0.
6. Chronological 2019–2022/2023–2026: 16 portable tests passed, seven uploaded output hashes independently checked, 3,163 scored stations, all 1-ft signed histogram totals reconciled.

The aggregate chronological 1-ft histogram is tracked in [CHRONOLOGICAL_SIGNED_ERROR_1FT.csv](./CHRONOLOGICAL_SIGNED_ERROR_1FT.csv). Detailed station outputs live only in the checksummed external ZIP, never in this Git repository.

## Integration and version gate (no change to main)

Do not change public 0.3.1 functions, their defaults, the dependency on detector 0.3.1, or the current setup/version metadata on the basis of development comparisons. In a **separate** opt-in research implementation review, consider:

- A deterministic P80/cap4 stage midpoint for comparison, with source timestamps and station metadata validated.
- An optional A/B/C/D grade to characterize year-to-year stability; do not present it as a probability, Action Stage guarantee or bankfull proof.
- Signed rise-rate/acceleration transition reporting as a **diagnostic only** until fixed-height stability beats storm-relative/null alternatives and independent hydraulic data corroborate it.
- An untouched geographically separated station evaluation or genuinely future source period; predeclare criteria, do not use those errors to tune the same rules.

Release checks: `ruff format --check`, `ruff check`, all portable `pytest` and public API regression tests, native Parquet source reproducibility, score-only-after-seal instrumentation, complete signed 1-ft bins including missing and tails, clean wheel/sdist build, `twine check`, a review of stage datum mismatches and unmatched stations, and peer review of physical interpretation.

A review branch or draft PR does **not** constitute publication of 0.3.2, nor does it justify modifying stable 0.3.1 behavior.
