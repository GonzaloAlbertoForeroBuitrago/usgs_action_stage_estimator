# E03-V16 DP1 + extreme-P90 guard (research candidate r1)

**Scope:** reproducible stage-window recurrence analysis, using only already-computed rising-limb derivatives and detected flood events. It is an *experimental research extension*, not an operational NOAA Action Stage predictor. It does not modify the original P00/E03 inputs.

> **Integration caveat:** The current source of `scripts/e03_v16_*.py`, the V16 DP1 specification, and `v16_higher_event_filter_*_r1.results.zip` were **not available** in the present environment. This commit package implements a documented, testable interpretation of DP1 based on the available archived discussion. Verify its event/window column schema and run a numerical regression test against the actual V16 DP1 before treating it as a replacement for V16.

## What the script does, in order

1. Reads `01_event_inventory` (one row per detected flood event) and `03_window_profiles` (all already-computed derivative windows). Accepted extensions: `.csv`, `.parquet`. Does not recompute derivatives or resample hydrographs.
2. Preserves events with `event_peak_stage_ft - event_start_stage_ft > 1 ft` (or a recorded `event_rise_ft > 1 ft`). Checks one unique event ID per detected event.
3. Retains the highest-rise `k` detected events at each station; records **all eligible** event IDs and selection flags. The default heuristic is `ceil(n*z²/4 / (margin²*(n−1)+z²/4))`, with `z=1.96`, `margin=0.15`, and a minimum of two events. The heuristic produces `k=9` for `n=10`, `k=36` for `n=200`. **This is not a statistical-significance test**, because high events are deliberately selected instead of randomly sampled. It is a finite-population sample-size *planning heuristic*; `k`, `n`, and supporting event counts are always reported. This replaces the unsupported idea that `30` automatically means statistically significant.
4. Applies a score threshold separately to the first derivative (rate of stage rise, ft/h) and cumulative-positive second-derivative score (ft/h), defaulting to the station-wide P50 of saved windows **after** higher-event selection. The `--score-floor-mode event_maxima` option independently analyzes P50 of one maximum per event, to quantify sensitivity to overlapping-window weighting.
5. For each event, unions its above-threshold first-derivative window intervals and second-derivative window intervals, then intersects those unions physically in stage space. One event contributes **at most one count** at any stage, even if it has hundreds of overlapping windows. Regions are quantized to 0.01 ft by default to avoid floating-point microintervals.
6. Sweeps all joint intervals to count recurrence at each stage; identifies supported local maxima (minimum two independent detected events), preserving the exact stage interval, event support, and Wilson 95% interval for the *conditional recurrence fraction*. The Wilson interval assumes the detected events are approximately independent; it does not certify flood independence or Action Stage accuracy.
7. **DP1 selector (explicitly defined here):** if there is one recurring concentration, choose it. If there are two, choose the more recurrent one. If there are three or more, compare only the two concentrations with highest stages and choose the more recurrent of those two. Break support ties with the higher stage. This is the archived 1/2/3+ selection logic; verify against the V16 definition.
8. **Extreme-P90 guard:** compute `P90(event_peak_stage_ft)` over **all** eligible events, not NOAA. If the DP1 stage exceeds that P90 **and** has fewer than `max(2, ceil(0.15 * selected_higher_events))` supporting events, look for supported concentration(s) at or below P90. Reapply DP1 to those supported alternatives. If no such concentration exists, **retain** the original DP1 and record `weak_extreme_no_supported_alternative`; never fabricate a new stage. A high stage above P90 with sufficient recurrence is also preserved. The original candidate, guard decision, and final candidate are saved side by side.
9. Only **after the candidates are fixed**, optionally join the NOAA reference table and optional previous V16 baseline. Save all individual signed errors, the min/max/mean/median, counts in `E < -5`, `[-5,0)`, `E = 0`, `(0,5]`, `E > 5`, plus all 1-ft histogram bins (including extremes). Generate full and zoomed plots like the previously discussed signed-error curves.

## Input schema

The main supported aliases are:

| File | Required field | Accepted examples |
|---|---|---|
| Events | Event ID | `event_id`, `event_key` |
| Events | Event peak in ft | `event_peak_stage_ft`, `flow_peak`, `peak_stage_ft` |
| Events | Event rise in ft | `event_rise_ft`, or `flow_peak` and `flow_start` |
| Windows | Event ID | `event_id`, `event_key` |
| Windows | Lower/upper stage | `window_lower_ft`, `window_upper_ft` |
| Windows | First-derivative score | `mean_first_ft_hr`, `first_rate` |
| Windows | Cumulative-second score | `cumulative_positive_second_ft_hr`, `second_cumulative` |
| NOAA evaluation (optional) | `state`, `site_id`, `action_stage_ft` | V5 historical coverage file if available |

If the V16 files have different names, add only their **documented** field aliases near the top of the script. Do not silently derive a candidate from an unrelated metric. The `--events` + `--windows` mode accepts a single station file pair, while `--input-root` discovers per-station folders `STATE/SITE/01_event_inventory.*` + `03_window_profiles.*` recursively.

## Installation and tests

Copy this package's `scripts/` and `tests/` files into the repository root. In the existing `stage_estimator` environment:

```bash
cd ~/Documents/usgs_mrms_research/usgs_action_stage_estimator
micromamba activate stage_estimator
python -m pip install numpy pandas matplotlib pyarrow pytest
python -m py_compile scripts/e03_v16_dp1_extreme_p90_guard.py
PYTHONPATH=scripts python -m pytest -q tests/test_e03_v16_dp1_extreme_p90_guard.py
```

A self-contained **synthetic** pilot has passed in the build environment. In that constructed example, the unguarded candidate was `24.75 ft` and the guard chose the separately supported `18.50 ft` concentration. These are synthetic values: **not USGS or national results**.

## Start with existing saved E03 stage-window files

```bash
python -u scripts/e03_v16_dp1_extreme_p90_guard.py \
  --input-root "$HOME/Documents/usgs_mrms_research/outputs/action_stage_estimator/E03/recurrent_dynamics_v8_p10_r2" \
  --limit 5 \
  --reference "$HOME/Documents/usgs_mrms_research/outputs/action_stage_estimator/E03/v5_error_distributions/historical_action_coverage.csv" \
  --output "$HOME/Documents/usgs_mrms_research/outputs/action_stage_estimator/E03/v16_dp1_extreme_p90_guard_r1"
```

The `recurrent_dynamics_v8_p10_r2` directory is an **illustrative source from the archived experiment**, not a verified path in the current repo. Prefer the actual V16 per-station evidence files after checking names and schema. For a single pilot station, use `--events <path> --windows <path> --state ALABAMA --site-id 02361000`.

Optional baseline comparison, **evaluation only**:

```bash
python -u scripts/e03_v16_dp1_extreme_p90_guard.py \
  --input-root "<V16_OUTPUT_ROOT>" \
  --baseline "<V16_PREVIOUS_STATION_SUMMARY.csv>" \
  --baseline-stage-col candidate_stage_ft \
  --reference "<NOAA_EVALUATION_STAGES.csv>" \
  --output "<NEW_OUTPUT_DIRECTORY>"
```

Use `--baseline-method <method>` if a baseline file contains multiple methods per station. The script refuses duplicate baseline station keys rather than selecting one using NOAA.

## Output manifest

- `01_station_candidates_and_errors.csv`: raw and guarded stages, P90 cutoff, support, per-station signed errors when NOAA available, reason for guard action, stage interval, method provenance
- `02_event_selection.csv`: exact eligible events, high-rise ranks, and selection flags
- `03_all_candidate_regions.csv`: all locally recurrent intervals and support counts/95% Wilson bounds
- `04_error_extremes_and_counts.csv`: all error minima/maxima/medians and counts outside ±5 ft, inside [-5,0] ft
- `05_signed_error_1ft_histogram.csv`: *all* untrimmed 1-ft signed-error-bin station counts
- `06_paired_transitions.json`: recovered/regressed stations and changed estimates
- `07_station_processing_issues.csv`: no silently dropped stations
- `08_run_manifest.json`: source files, thresholds, evidence count, versions, target-leakage controls
- `signed_error_distribution_full.png` and `signed_error_distribution_minus20_plus10.png`: curves suitable for side-by-side methodological review. Zoom **does not remove** outliers from CSV or the full plot.

## Scientific cautions and next experiment

- NOAA Action Stage is an operational reference and is **not automatically equivalent to bankfull**; the selected recurrent dynamic interval is a candidate, not a validated threshold.
- No method independent of NOAA can guarantee `estimated_stage <= NOAA_Action_Stage` or a `-5 to 0 ft` error for every unobserved station. The study must report all overestimates and severe negative tails.
- Event-selection uncertainty, geographic shifts, gauge datum compatibility, limited observed flood records, and event detection independence remain important.
- Evaluate **paired stations only** across DP1 unguarded, DP1 guarded, and original V16; retain stations without valid evidence as a separate outcome. Do not choose P90/support parameters after seeing held-out NOAA errors. Perform geographic or watershed-grouped held-out validation before adopting new defaults.
- The next controlled ablation is a **2 x 2** design holding source windows fixed: original/upper-event filter x unguarded/P90-guarded. This separates the effect of the higher-event filter from the effect of the extreme-tail guard. A later sensitivity experiment can predeclare score P50 versus P75 (not select per-station based on NOAA).
