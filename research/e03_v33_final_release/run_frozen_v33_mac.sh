#!/usr/bin/env bash
set -euo pipefail
REPO="$(git rev-parse --show-toplevel)"
cd "$REPO"
HERE="$REPO/research/e03_v33_final_release"
SOURCE="${V33_SOURCE_ZIP:-tmp_work/e03_v31_NATIONAL_REUSABLE_RESULTS_WITH_SIGNED.zip}"
OUTPUT="${V33_RELEASE_OUTPUT:-tmp_work/e03_v33_FINAL_RELEASE_NATIONAL_REPLAY}"
[[ -f "$SOURCE" ]] || { echo "Missing original V31 source: $SOURCE" >&2; exit 2; }
python "$HERE/scripts/e03_v33_conservative_consensus.py" predict --source "$SOURCE" --output "$OUTPUT" --source-policy frozen
python "$HERE/scripts/e03_v33_conservative_consensus.py" evaluate --source "$SOURCE" --output "$OUTPUT" --source-policy frozen --bootstrap-reps 2000
python "$HERE/scripts/e03_v33_conservative_consensus.py" verify --source "$SOURCE" --output "$OUTPUT" --source-policy frozen
printf 'V33_FROZEN_RELEASE_REPLAY_OK\n'
