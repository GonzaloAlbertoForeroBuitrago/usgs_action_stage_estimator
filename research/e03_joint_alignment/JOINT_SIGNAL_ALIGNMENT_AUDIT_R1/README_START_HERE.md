# E03 — Joint Signal Alignment Audit R1

**Status: tested source-only diagnostic, NOT a replacement for V27/V33.**

## The decisive question

The previous Joint Original Windows R1 produced only **836 full-limb** and **149 upper-limb** supported predictions among 3,717 stations, even though the upper-limb original-window QC had substantial event/year availability. We need to distinguish:

1. Does first-derivative stage-rise-rate recurrence exist without second-derivative recurrence, or vice versa?
2. Do strong first and positive-rate-change windows really overlap for the **same** independent events, but only across short continuous stage intervals missed by a fixed 0.5-ft sampling grid?
3. Do independent floods' strong signals align within a broader **1-ft stage band**, even though not at exactly the same stage?
4. Or is there no sufficient independent-event recurrence at all?

No new derivative formulas, no event-filter changes, no NOAA-driven stage selection, and **no automatic lowering of minimum recurrence support**.

## Required existing files on Mac

- `tmp_work/JOINT_RISING_WINDOWS_R1/scripts/e03_joint_original_windows.py` (frozen original-window functions)
- `tmp_work/e03_v32_ADAPTIVE_SIGNED_NATIONAL_RESULTS.zip` (frozen V32 source-only event membership)
- `tmp_work/e03_JOINT_ORIGINAL_WINDOWS_R1_NATIONAL_RESULTS.zip` (frozen 0.5-ft grid national results for regression)
- `tmp_work/e03_v33_CANONICAL_REAUDIT_RESULTS.zip` (retrospective evaluation only)
- Original V32 per-station caches at `~/Documents/usgs_mrms_research/outputs/action_stage_estimator/E03/v32_adaptive_signed_r2_national/stations/STATE/SITE/08_original_complete_1ft_windows.csv.gz`.

## Mac commands (always begin from repository root)

```bash
cd ~/Documents/usgs_mrms_research/usgs_action_stage_estimator
micromamba activate stage_estimator
unzip -o tmp_work/USGS_E03_JOINT_SIGNAL_ALIGNMENT_AUDIT_R1.zip -d tmp_work/
bash tmp_work/JOINT_SIGNAL_ALIGNMENT_AUDIT_R1/run_controls_mac.sh \
  2>&1 | tee tmp_work/e03_joint_alignment_controls_r1.log
```

Only if controls finish with `JOINT_ALIGNMENT_CONTROLS_OK`:

```bash
caffeinate -dimsu bash tmp_work/JOINT_SIGNAL_ALIGNMENT_AUDIT_R1/run_national_mac.sh \
  2>&1 | tee tmp_work/e03_joint_alignment_national_r1.log
```

Upload `tmp_work/e03_JOINT_SIGNAL_ALIGNMENT_AUDIT_R1_NATIONAL_RESULTS.zip` (or the log if a fail-closed check stops).

## Six mutually informative source-only views per band

- `first_exact`: continuous-stage independent recurrence of strong rise rate.
- `second_exact`: continuous-stage independent recurrence of strong cumulative positive rise-rate changes.
- `joint_exact`: same-event overlap of those two strong signals, **positive interval width ≥0.01 ft**, evaluated at exact interval atoms, not a sampled stage grid.
- `joint_bin_1ft`: joint-overlap events aggregated within a 1-ft stage band with ≥0.05-ft interval occupancy. This allows strong intervals in different floods at different positions inside the same bin; it does **not** demonstrate a common precise stage.
- `joint_bin_1ft_shift05`: same as above, bins shifted 0.5 ft, diagnosing arbitrary grid-origin sensitivity.
- `joint_same_bin_1ft`: two strong windows in the **same flood** touch the same 1-ft band, but may be at different stages and never actually overlap. This is a *proximity diagnostic only*, not true simultaneous dynamics.

All six are computed in `all_0_100` and `upper75_25_100`, keeping the original V32 flood inventory and the same frozen per-station, per-event signal thresholds from original R1. Every reported supported stage still requires at least **3 independent events from 2 water years**.

## Outputs

- `REFERENCE_FREE/01_station_alignment_candidates.csv.gz`: all 3,717 stations × 2 bands × 6 methods.
- `REFERENCE_FREE/03_coverage_by_method.csv`: valid/abstaining stations per method.
- `REFERENCE_FREE/04_grid_vs_exact_joint_stationwise.csv.gz`: whether original 0.5-ft-sampled R1 and exact continuous-stage analysis differ.
- `REFERENCE_FREE/05_first_second_joint_independent_support.csv`: direct national attribution of signal alignment.
- `REFERENCE_FREE/02_errors.csv`: per-station failures, with a hard stop if any exist.
- `EVALUATION_ONLY/01_station_signed_errors.csv.gz`, `02_full_error_counts.csv`, `03_1ft_signed_error_histograms.csv`: NOAA and datum screening are read **only after** source-only output is saved with checksum.

## Scientific interpretation and decision gate

If continuous exact overlap recovers substantial stations relative to the previous R1 0.5-ft sampled method, then discretization was a significant problem. If only the 1-ft bin/co-bin variants recover stations, that indicates stage dispersion or first-versus-second signal displacement, **not same-stage coincidence**. If independent first and second recurrence is available but joint recurrence is not, the requirement of same-event alignment is the bottleneck. If none improves coverage without creating >5-ft positive errors or losing predictions, retain frozen V33 as the best established candidate.

**Important:** Repeated development on this same national cohort means improved retrospective error counts alone cannot establish unseen predictive performance. NOAA Action Stage cannot be used to choose per-station stage candidates, method variants, stage-bin offsets, or thresholds.

Terminology: The first derivative is stage-rise rate, not physical flow velocity. The V32 cumulative-positive score is a positive increase in stage-rise rate, not guaranteed instantaneous acceleration in ft/h². The exact overlap minimum and 1-ft bin occupancy are predeclared diagnostics and must not be tuned with NOAA.
