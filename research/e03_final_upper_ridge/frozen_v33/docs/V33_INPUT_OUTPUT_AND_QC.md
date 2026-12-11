# Source contracts, output layout, QC and reproducibility

## Frozen input and provenance

The only required original source is `tmp_work/e03_v31_NATIONAL_REUSABLE_RESULTS_WITH_SIGNED.zip` with SHA-256:

`13c1653443235e3f57f70c0aa27dc50cefb5426a03f917efd283d71e4cf2e941`.

The **prediction** stage reads exactly the following NOAA-free tables:

1. `REFERENCE_FREE/V31/01_reference_free_national_predictions.csv.gz` (3,717 stations; V27 and V31 Upper stage fields).
2. `REFERENCE_FREE/INPUTS/V27_FULL_SPECTRUM_NOAA_FREE.zip::01_reference_free_national_predictions.csv.gz` (independent V27 stage regression check).
3. `REFERENCE_FREE/INPUTS/V31_MULTISIGNAL_ATLAS.zip::02_ALL_reference_free_candidate_methods.csv.gz` (single exact type `V20_stage_bin_p75_all`; 3,523 station records).

The NOAA evaluation stage opens `EVALUATION_ONLY/02_all_strict_station_errors_EVALUATION_ONLY.csv.gz` **only after prediction values have been written, checksummed, and locked**. It derives the single reference per strict station from rows where `method == v27_coverage_stage_ft` and tests consistency with the independent archived V27 stage.

No V31/V32 signed events or new P00 waveforms are required for this *frozen consensus* experiment. This is intentional: it isolates the estimator choice from changing waveform preprocessing and avoids repeating expensive upstream national computations.

## Protections

- `site_id` is read and exported as text, including leading zeros.
- All merges require unique `(state, site_id)` keys.
- Missing or malformed stages, V20 evidence basis changes, non-NOAA-free candidate flags, source SHA changes, V27 internal mismatches, and altered saved predictions produce explicit failures.
- A station with missing V27 is not assigned a fictitious stage, even if a V20 percentile exists.
- Model parameters and source identifiers are constant, never chosen using a station's reference.
- Every missing result remains visible on the 3,717-scheduled-station output and the 3,163-station retrospective cohort.
- Prediction and evaluation files reside under separate `REFERENCE_FREE/` and `EVALUATION_ONLY/` directories.
- All sourced data are unchanged and the original ZIP is not repacked into the final results to avoid an unnecessary 143 MB duplicate.

## Outputs and Mac path

`tmp_work/V33_CONSERVATIVE_CONSENSUS_R1_RESULTS/` contains:

- `REFERENCE_FREE/01_station_candidates.csv.gz` — every station's V27 stage, V20 P75 stage, V31 Upper context, V33 stage, source evidence, fallback status, and stage deltas.
- `REFERENCE_FREE/00_prediction_manifest.json` — formula, source and output SHA-256, NOAA-free declaration, event/source provenance, full decision counts.
- `EVALUATION_ONLY/01_strict_stationwise_signed_errors.csv.gz` — 4 methods × 3,163 stations, with no rows discarded for missing predictions.
- `EVALUATION_ONLY/02_strict_stationwise_comparison.csv.gz` — full wide station-level comparison and frozen baseline verification.
- `EVALUATION_ONLY/03_signed_error_summary.csv` — counts in `(< -5)`, `[−5,0)`, `0`, `(0,5]`, `(>5)`, missing, plus min/max/median and percentiles.
- `EVALUATION_ONLY/04_full_signed_error_histogram_1ft.csv` — complete 1-ft bin intervals for all methods, **not clipped**.
- `EVALUATION_ONLY/05_paired_transitions.csv` — V27→V33 recoveries/regressions and preferred transitions.
- `EVALUATION_ONLY/06_extremes.csv` — 15 highest and lowest errors per method.
- `EVALUATION_ONLY/07_by_state.csv` — state-by-state stratification.
- `EVALUATION_ONLY/08_state_block_bootstrap_DESCRIPTIVE.csv` — 2,000 resamples of geographic state units, qualitative uncertainty only.
- `FIGURES/01_full_signed_error_histograms.png` and `02_error_category_counts.png`.

Final upload ZIP created by Mac runner:

`tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip`.

## Additional note on future data

By default the source SHA is hard-frozen. The Python CLI supports `--source-policy compatible` **only** for intentionally different future archives with the same input structure. Such evaluation must not be pooled with this frozen 3,163-station cohort and cannot be called prospective if the NOAA labels helped choose the source or parameters.

## Tests and expected messages

`python -m pytest -q tmp_work/V33_CONSERVATIVE_CONSENSUS_R1/tests/test_e03_v33_conservative_consensus.py`

`NOAA_FREE_PREDICTION_OK ...`

`EVALUATION_ONLY_OK 3163`

`V33_VERIFICATION_OK 3717 station predictions, 3163 evaluated stations`

`V33_FROZEN_NATIONAL_COMPLETE tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip`

## Single reproducible command

```bash
bash tmp_work/V33_CONSERVATIVE_CONSENSUS_R1/scripts/run_v33_national_mac.sh \
  2>&1 | tee tmp_work/e03_v33_consensus_r1.log
```
