#!/usr/bin/env bash
set -euo pipefail
REPO="$(git rev-parse --show-toplevel)"
cd "$REPO"
HERE="$REPO/research/e03_v33_final_release"
python "$HERE/scripts/e03_v33_feature_table.py" \
  --features "$HERE/examples/reference_free_features.csv" \
  --provenance "$HERE/examples/source_provenance_EXAMPLE.json" \
  --output "tmp_work/e03_v33_FINAL_RELEASE_EXAMPLE"
echo V33_FEATURE_EXAMPLE_OK
