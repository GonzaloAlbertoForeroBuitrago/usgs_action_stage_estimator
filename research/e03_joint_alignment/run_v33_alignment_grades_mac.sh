#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
for f in tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip tmp_work/e03_JOINT_SIGNAL_ALIGNMENT_AUDIT_R1_NATIONAL_RESULTS.zip; do
 if [[ ! -f "$f" ]]; then echo "MISSING SOURCE ONLY INPUT: $f" >&2; exit 2; fi
done
python research/e03_joint_alignment/next_step/e03_v33_alignment_evidence_grade.py \
  --v33-zip tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip \
  --alignment-zip tmp_work/e03_JOINT_SIGNAL_ALIGNMENT_AUDIT_R1_NATIONAL_RESULTS.zip \
  --output tmp_work/e03_v33_ALIGNMENT_EVIDENCE_GRADE_R1
echo 'E03_V33_EVIDENCE_GRADE_COMPLETE'
