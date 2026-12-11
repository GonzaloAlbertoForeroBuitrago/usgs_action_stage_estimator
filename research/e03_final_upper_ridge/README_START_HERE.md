# E03 Final Upper Supported-Ridge Challenge — R1

**2026-12-11 | Result: NO PROMOTION. Frozen V33 selected as the final research-stage estimator.**

This checkpoint finishes the single challenger that was predeclared in `E03_FINAL_DECISION_GATE_R1`. It does **not** introduce a new final algorithm: the challenger fails the predeclared national decision gate. Keep `E03-V33 Conservative Consensus` as the best established **retrospective research estimator**, and retain `V27 Coverage` as its benchmark. Neither is operationally validated or necessarily the true channel bankfull elevation.

## National findings (canonical strict cohort, 3,163 stations)

| Signed-error outcome (estimate – NOAA; ft) | Frozen V33 | Upper-ridge R1 |
|---|---:|---:|
| Preferred `[-5, 0)` | **2,105** | 2,055 |
| Within `[-5, +5]` | 2,583 | 2,586 |
| Below `-5` | 496 | 482 |
| Above `+5` | **41** | 52 |
| Missing prediction | 43 | 43 |
| Min signed error | -24.30875 | -24.30875 |
| Max signed error | +13.26625 | +13.26625 |

The challenger selected an upper hydrodynamic candidate at **166 of 3,717** development-inventory stations; **151** changes were in the strict cohort. The median strict-cohort uplift was **2.72825 ft**. Among those 151, 14 crossed **into** `±5 ft` and 11 crossed **out of** it; 13 entered the preferred negative band and 63 left it. Do not interpret the modest ±5 improvement as success relative to the preferred goal.

## Why we stopped

The final decision gate required no decrease in `[-5,0)` coverage, no reduction in `±5` coverage, no increase in below−5 or above+5 counts, and no new missing predictions. **The challenger fails** the preferred-range and overestimation conditions. Per the frozen plan, **do not retune the upper-ridge thresholds on this repeatedly studied national cohort.** Archive this negative experiment and finalize V33.

## What was tested (prediction is NOAA-free)

The source-only selector used archived V20 stage regions with independent recurrence evidence (`joint_events`, `distinct_water_years`), stage exposure, percentile ranks of stage-rise rate and accumulated positive rate-change, and four original width rules. Compared with the strongest local V20 region within 1 ft of V33 **for each width rule**, a higher region must:

- lie 1–8 ft above V33 by lower interval bound;
- have at least five joint events across three water years;
- increase exposure-adjusted recurrence by at least 0.05, both derivative percentile ranks by at least 0.025;
- be corroborated by a second width rule at a stage within 0.5 ft.

Cross-width persistence **does not mean independent events across widths**. No stage uplift is permitted if the rule fails; V33 abstentions remain abstentions. The selected upper stage is the measured center of the stronger V20 region, not a NOAA-fitted offset.

The archived V20 concentration source uses `derivative_quantile = 0.5`. The `V20_stage_bin_p75_all_stage_ft` label in V33 is a P75 percentile **over stage bins**, not a P75 derivative filter. The two must not be conflated.

## Run on your Mac

Put `USGS_E03_FINAL_UPPER_RIDGE_R1.zip` in `tmp_work`, then run from the repository root:

```bash
cd ~/Documents/usgs_mrms_research/usgs_action_stage_estimator
micromamba activate stage_estimator
unzip -o tmp_work/USGS_E03_FINAL_UPPER_RIDGE_R1.zip -d tmp_work/
bash tmp_work/E03_FINAL_UPPER_RIDGE_R1/run_final_mac.sh \
  2>&1 | tee tmp_work/e03_final_upper_ridge_r1.log
```

The runner reads existing frozen archives:

```
tmp_work/e03_v31_NATIONAL_REUSABLE_RESULTS_WITH_SIGNED.zip
tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip
tmp_work/e03_v33_CANONICAL_REAUDIT_RESULTS.zip
```

It writes a **sealed NOAA-free prediction** first, and only then a separate retrospective evaluation, to:

```
tmp_work/E03_FINAL_UPPER_RIDGE_R1_RESULTS/
tmp_work/e03_FINAL_UPPER_RIDGE_R1_RESULTS.zip
```

The package already includes an independently rerun national result (`EXAMPLE_RESULTS`) so another national replay is optional for research and reproducibility, not required for the decision.

## File layout

- `scripts/e03_final_upper_ridge.py`: frozen two-phase challenger, input validation and source checksums.
- `tests/test_final_upper_ridge.py`: 12 regression and scientific-contract tests.
- `EXAMPLE_RESULTS/REFERENCE_FREE/`: 3,717 station-level candidates, source-only reasons, manifest, and SHA256.
- `EXAMPLE_RESULTS/EVALUATION_ONLY/`: 3,163 matched station errors, complete 1 ft histograms, paired transitions, state-level counts and decision.
- `frozen_v33/`: original V33 source code and documents preserved for provenance, **unchanged**.
- `docs/FINAL_RESEARCH_DECISION.md`: research closeout, limitations, and final algorithm decision.

## Scientific limits

- NOAA Action Stage is an operational reference and need not equal bankfull.
- Stage-rise rate is not current velocity; cumulative positive changes in rise rate are not instantaneous acceleration.
- Event-level and multiwidth concentrations may be correlated. Count independent events and water years; do not count each window as independent evidence.
- The historical strict cohort (3,163) was repeatedly studied. These are retrospective comparisons, **not unbiased external validation**.
- 101 stations have unresolved reference-basis review warnings; 400 strict-included stations lack verified gage zero. The finalized code must preserve historical-coverage and datum flags in evaluation outputs.
- 97 development stations have no V33 estimate, including 43 in the strict cohort; preserve abstention and reason, do not fabricate a stage.

**Final algorithm from this chapter: frozen V33, not the upper-ridge challenger.**

## Commit the final research checkpoint (optional, after reviewing)

This keeps prior unrelated untracked files out of the commit, and refuses to overwrite differing existing files:

```bash
bash tmp_work/E03_FINAL_UPPER_RIDGE_R1/install_commit_mac.sh
git add research/e03_final_upper_ridge
git diff --cached --stat
git commit -m "research(e03): finalize V33 after upper-ridge challenge"
```

The commit is local; pushing to GitHub requires a separate user command.
