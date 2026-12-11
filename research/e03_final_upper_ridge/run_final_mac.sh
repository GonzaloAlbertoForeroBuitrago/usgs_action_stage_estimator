#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/Documents/usgs_mrms_research/usgs_action_stage_estimator"
PKG=tmp_work/E03_FINAL_UPPER_RIDGE_R1
OUT=tmp_work/E03_FINAL_UPPER_RIDGE_R1_RESULTS
python -m pytest -q "$PKG/tests/test_final_upper_ridge.py"
python -u "$PKG/scripts/e03_final_upper_ridge.py" predict \
 --v31 tmp_work/e03_v31_NATIONAL_REUSABLE_RESULTS_WITH_SIGNED.zip \
 --v33 tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip \
 --output "$OUT"
# NOAA is introduced only after reference-free predictions have been written,
# checksum-sealed, and internally verified.
python -u "$PKG/scripts/e03_final_upper_ridge.py" evaluate \
 --canonical tmp_work/e03_v33_CANONICAL_REAUDIT_RESULTS.zip \
 --output "$OUT"
# Package only frozen results and evaluation records, not repeated large sources.
python "$PKG/scripts/plot_final_comparison.py" --output "$OUT"
(cd tmp_work && zip -qr e03_FINAL_UPPER_RIDGE_R1_RESULTS.zip E03_FINAL_UPPER_RIDGE_R1_RESULTS)
echo "E03_FINAL_UPPER_RIDGE_R1_COMPLETE tmp_work/e03_FINAL_UPPER_RIDGE_R1_RESULTS.zip"
