# E03 Joint Original 1-ft Rising-Limb Windows — R1

**Status: controlled national research experiment, NOT a validated Action Stage model.**

This package tests the one specific hydrological hypothesis derived from the national R1 QC: do high rising-stage rate **and** cumulative positive rate-change signals recur at more useful stages when original complete 1-ft windows below the first 25% of each large flood's stage rise are removed?

## Exact frozen source and comparison

- Read the **existing** V32 `adaptive_p75_floor2` independent flood membership and its cached **original** 1-ft windows. No P00 reprocessing, derivative recalculation, changes to event filtering, window widths, or hydrological sampling.
- Compare two predeclared bands: `all_0_100` and `upper75_25_100`. **Both original window bounds** must lie in the allowed portion of the event's observed start-to-peak stage rise; the window midpoint is not sufficient.
- Choose station-level magnitude thresholds from the **median of event-level maxima** for the first-derivative rise rate (ft/h) and cumulative positive change in rise rate (ft/h), computed from eligible original `all_0_100` windows. This gives one vote per flood at the threshold-setting step and the **same intensity thresholds for both bands**.
- Sample stage heights every 0.5 ft. At each sampled stage, within one independent event, require evidence from a high-first-derivative window and a high-positive-rate-change window that both **cover the same stage**. Multiple overlapping windows inside one flood give only one event vote.
- Primary mode `overlapping_windows` allows the first and second signals to come from different original 1-ft windows that overlap at that stage. Secondary `same_window` requires both signals in the **same** original window; report separately, do not substitute silently.
- A candidate needs **≥3 distinct events and ≥2 water years**. Among qualifying stage heights, choose most recurring independent events, then higher Wilson lower-95% rate among **window-exposed** events, then higher median joint magnitude, then higher stage. No NOAA in this decision.
- Preserve support events, years, physical-event exposure (all selected floods traversing the height), window-exposed events (actually with a qualifying valid full window at the height), stage region rankings, original window counts, and full event identifiers for the winning stages.
- NOAA Action Stage and V27/V33 benchmark labels are loaded **only after** reference-free national predictions have been completed and aggregated. The evaluator uses the canonical strict 3,163-station cohort; it never adjusts the selected candidates.

**Important:** The source positive-change metric is the original V32 cumulative positive increment of stage-rise rate, in **ft/h**. It is **not** automatically a physical instantaneous acceleration in ft/h². Likewise, the first derivative is stage rise rate, not water-particle velocity.

The station-level thresholds and stage grid are a **new, predeclared experimental selection rule**, not a frozen V27/V33 rule. The paired band comparison isolates only window inclusion under this new rule; it does *not* establish out-of-sample accuracy, because the 25% cutoff was motivated by retrospective national results.

## Install — put the ZIP in `tmp_work/`

From the REPOSITORY ROOT (not while inside `tmp_work`):

```bash
cd ~/Documents/usgs_mrms_research/usgs_action_stage_estimator
micromamba activate stage_estimator
unzip -o tmp_work/USGS_E03_JOINT_ORIGINAL_WINDOWS_R1.zip -d tmp_work/
```

## Run 4 controls and regression tests first

```bash
bash tmp_work/JOINT_RISING_WINDOWS_R1/run_controls_mac.sh \
  2>&1 | tee tmp_work/e03_joint_original_windows_controls_r1.log
```

Expected success marker: `JOINT_ORIGINAL_WINDOWS_CONTROLS_OK`.

## Run nationally after control success

```bash
caffeinate -dimsu bash tmp_work/JOINT_RISING_WINDOWS_R1/run_national_mac.sh \
  2>&1 | tee tmp_work/e03_joint_original_windows_national_r1.log
```

Expected markers: `JOINT_WINDOW_PREDICT_DONE 3717`, `JOINT_WINDOW_AGGREGATE_OK 3717`, `JOINT_WINDOW_EVALUATION_OK strict_stations=3163`, and `JOINT_ORIGINAL_WINDOWS_NATIONAL_RUN_OK`.

Upload exactly this file:

`tmp_work/e03_JOINT_ORIGINAL_WINDOWS_R1_NATIONAL_RESULTS.zip`

If anything fails, upload `tmp_work/e03_joint_original_windows_national_r1.log` and, if relevant, `tmp_work/JOINT_ORIGINAL_WINDOWS_R1_OUTPUT/stations/STATE/SITE/00_error_traceback.txt` instead of rerunning other national experiments.

## Safeguards from prior project failures

1. Retains all 3,717 original V32 sites. The 123 with no adaptive-P75 selected floods are explicit `no_selected_events`, **not** missing cache failures.
2. Verifies the original window geometry is exactly 1 ft, preserves USGS station IDs as text, checks cached start/peak metadata against the saved event membership, and rejects label columns in prediction sources.
3. Fails closed when event counts or water-year counts differ from the previously completed national window QC; does not repair missing IDs by row ordering.
4. The `--resume` option reuses only station outputs matching the current script and frozen V32 source SHA-256; all station-level evidence is saved under `tmp_work/JOINT_ORIGINAL_WINDOWS_R1_OUTPUT/stations/`.
5. Explicit no-prediction reasons and support totals are included; failure of an input-cache/QC station blocks canonical evaluation rather than improving results through silent exclusions.
6. Keeps NOAA-free outputs in `REFERENCE_FREE` and labels/error histograms in `EVALUATION_ONLY`; source checksum, parameters, and counts go in the manifest.

## Files saved

`REFERENCE_FREE/01_station_predictions.csv.gz`: all 3,717 × 2 bands × 2 overlap modes, including missing records. `02_stage_regions_top20.csv.gz`: ranked candidate-height diagnostics. `03_winning_event_votes.csv.gz`: exact supporting event IDs and signal scores for each winner. `04_station_processing_qc.csv.gz`: errors and processed-event support. `05_prediction_coverage.csv`: missing vs supported counts. Full station-specific rankings are retained separately on Mac.

`EVALUATION_ONLY/01_station_signed_errors.csv.gz`: all strict station-method comparisons (V27, V33 and joint-window variants). `02_signed_error_summary.csv`: exact signed-error category counts, min, max, median, and missing. `03_histogram_1ft.csv`: complete 1-ft histograms. `04_original_window_joint_signed_error_histograms.png`: distribution graphic.

**Decision rule:** Only consider the band approach promising if its advantage over its exact all-window joint baseline survives paired station accounting, no large loss of recurrence coverage, and acceptable positive tail. V27/V33 remain untouched. Do not retroactively tune the new intensity threshold against NOAA.
