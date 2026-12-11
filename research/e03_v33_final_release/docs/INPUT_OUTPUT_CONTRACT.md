# Feature-level interface contract

`e03_v33_feature_table.py` accepts a `.csv` or `.csv.gz` with **exactly** these fields:

| Column | Meaning |
|---|---|
| `state` | Original state token as used by station inventory |
| `site_id` | USGS ID string, including leading zeros (5–14 digits) |
| `v27_coverage_stage_ft` | Existing upstream V27 reference-free candidate in feet; optional cell (NaN means abstain) |
| `v20_stage_bin_p75_all_stage_ft` | Existing V20 stage-bin P75 candidate in feet; optional cell (NaN means V27 fallback) |

No NOAA reference, Action Stage, reference error, datum-adjustment target, or extra feature columns are accepted. Finite numeric stage inputs are required if present; duplicated `(state,site_id)` keys are rejected.

A provenance JSON is **required** and must contain:

- `feature_source_id`: unique nonempty source identifier
- `v27_producer`, `v20_producer`: nonempty pipeline/version labels
- `noaa_used_in_stage_generation`: `false`
- `same_stage_basis_verified`: `true`
- `units`: `"ft"`

Provenance metadata states what the data producer has verified; it is not an independent validation of real-world datum metadata.

Outputs: a deterministic `REFERENCE_FREE/01_station_predictions.csv.gz` containing input stages, selected V33 stage, status and delta fields, plus `REFERENCE_FREE/00_prediction_manifest.json` with input SHA-256, output SHA-256 and stage decision counts. No NOAA labels are read or written.

Frozen national legacy runner separately provides `predict`, `evaluate`, `verify`, `package`, and archives the strict comparison with station-wise error and full 1-ft histograms.
