# E03 V33 — Final frozen research release R1

**Status:** reproducible retrospective research estimator; **not** an official NOAA threshold, verified bankfull stage, operational flood warning, or externally validated production model.

## Scientific objective

Estimate a characteristic stage from recurring strong rising-limb stage-rate and stage-acceleration evidence across independent floods, preferably near but below NOAA Action Stage, **without** using NOAA in feature construction or prediction. NOAA is used only for retrospective evaluation after a stage estimate is sealed.

## Frozen decision

`H_V33 = 0.75 * H_V27_Coverage + 0.25 * H_V20_stage-bin-P75`. If a V20 stage is absent, use V27 unchanged; if V27 is absent, abstain. These weights were selected after examining the development population and are **not** independent prospective validation.

V20 "stage-bin P75" is a percentile of qualifying **stage bins**, NOT the 75th percentile of first/second derivative magnitudes. The final V33 result is a **consensus stage proxy**, not necessarily the position of the local maximum acceleration.

## Two interfaces

1. `scripts/e03_v33_conservative_consensus.py`: **byte-for-byte frozen original**. Accepts the archived national V31 ZIP and provides `predict`, `evaluate`, `verify`, `package` subcommands.
2. `scripts/e03_v33_feature_table.py`: lightweight NOAA-free stage feature table interface. Requires precomputed V27 and V20 stage values and an explicit provenance manifest. Does **not** run USGS/P00 hydrographs, detect events, generate V27/V20 features, retrieve NOAA, or validate datum metadata itself.

## Quick start from repository root on Mac

```bash
micromamba activate stage_estimator
bash research/e03_v33_final_release/run_feature_example_mac.sh
# To reproduce frozen national V33 using V31 archive already in tmp_work:
bash research/e03_v33_final_release/run_frozen_v33_mac.sh
```

For an independent feature table:

```bash
python research/e03_v33_final_release/scripts/e03_v33_feature_table.py \
  --features /path/to/reference_free_v27_v20_features.csv \
  --provenance /path/to/verified_upstream_provenance.json \
  --output tmp_work/V33_FINAL_FEATURE_PREDICTIONS
```

**Do not feed NOAA Action Stage to either prediction interface.** Later evaluation must use the authoritative P00 reach and datum protocol.

## Reproducibility and release controls

- The exact frozen source file SHA256 is in `docs/FROZEN_PROVENANCE.json`.
- All IDs preserve leading zeroes; all inputs require unique `(state,site_id)`.
- Full scheduled inventories retain missing/abstained predictions.
- The canonical cohort and decision comparisons are in `evidence/EVALUATION_ONLY/`.
- Source-only prediction and label-containing evaluation artifacts must remain separate.
- Historical research outside this directory is not staged by release tooling.

Read `docs/SCIENTIFIC_METHOD.md`, `docs/FINAL_NATIONAL_DECISION.md` and `docs/LIMITATIONS_AND_NEXT_VALIDATION.md` before making an operational or bankfull-stage claim.
