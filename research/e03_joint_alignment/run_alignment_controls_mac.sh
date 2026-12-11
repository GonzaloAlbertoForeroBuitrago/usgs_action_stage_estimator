#!/usr/bin/env bash
set -euo pipefail
REPO="$(git rev-parse --show-toplevel)"
cd "$REPO"
R=research/e03_joint_alignment
SCRIPT="$R/JOINT_SIGNAL_ALIGNMENT_AUDIT_R1/scripts/e03_signal_alignment_audit.py"
R1="$R/JOINT_RISING_WINDOWS_R1/scripts/e03_joint_original_windows.py"
OUT=tmp_work/e03_alignment_committed_source_CONTROLS
python -m pytest -q "$R/JOINT_RISING_WINDOWS_R1/tests" "$R/JOINT_SIGNAL_ALIGNMENT_AUDIT_R1/tests" "$R/tests"
python "$R/verify_snapshot.py"
for f in tmp_work/e03_v32_ADAPTIVE_SIGNED_NATIONAL_RESULTS.zip tmp_work/e03_JOINT_ORIGINAL_WINDOWS_R1_NATIONAL_RESULTS.zip; do
  if [[ ! -f "$f" ]]; then echo "MISSING FROZEN INPUT: $f" >&2; exit 2; fi
done
python -u "$SCRIPT" predict --controls --fail-fast --r1-source "$R1" --output "$OUT"
python -u "$SCRIPT" aggregate --controls --r1-source "$R1" --output "$OUT"
echo 'E03_COMMITTED_ALIGNMENT_CONTROLS_OK'
