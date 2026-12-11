# E03 Joint Stage-Signal Alignment — research checkpoint (2026-12-10)

**Research-only; not an operational warning stage or bankfull estimator.**

This checkpoint commits the **original-window joint-signal experiment**, its follow-up **continuous-stage alignment audit**, the negative and positive national findings, and a bounded next diagnostic for V33. It is intentionally **not** a new production estimator: **V33 is frozen** and V27 remains its comparator.

## Objective

Infer a **characteristic recurrent rising-limb stage** from independently repeated strong first and second **stage derivatives**—preferably near but below NOAA Action Stage—without using NOAA during event selection, window scoring, recurrence ranking, or stage prediction. NOAA is used solely for retrospective evaluation after predictions are saved. The preferred signed difference is `[-5,0)` ft, and all errors, exclusions and abstentions must be reported.

## Decisions reached

1. **Do not enforce exact joint acceleration/rise-rate recurrence as a mandatory V33 gate.** Only 980 of 3,717 stations support a full-rise continuous-stage joint candidate, versus 3,044 with separately recurrent first- and second-derivative signals.
2. The 0.5-ft grid contributed to fragmentation: full-rise joint support increases from 836 (grid) to 980 (continuous overlap). Widening the grid increases counts further, but **same-bin is not exact co-occurrence**.
3. Trimming to the **25–100%** rising-limb band retains many full 1-ft windows but removes second-derivative recurrence and produces only 187 exact-joint supported stations.
4. **Retain the frozen V33 75/25 consensus** as the leading retrospective research estimator. It has 2,105 preferred `[−5,0)` and 2,583 within ±5 ft among 3,163 strict cohort stations, versus 2,089 and 2,535 for V27 Coverage.
5. Treat new first/second/joint recurrence results as **diagnostic evidence for stage support**, not as a replacement stage or as evidence of actual bankfull without additional hydraulic measurements.

Read [National findings](docs/NATIONAL_FINDINGS.md), [Methods and provenance](docs/METHOD_AND_PROVENANCE.md), and [Next steps](docs/DECISION_AND_NEXT_EXPERIMENT.md) before using the source.

## Committed layout

- `JOINT_RISING_WINDOWS_R1/scripts/e03_joint_original_windows.py`: frozen, original 1-ft-window joint method (unchanged).
- `JOINT_SIGNAL_ALIGNMENT_AUDIT_R1/scripts/e03_signal_alignment_audit.py`: frozen exact-overlap and stage-bin diagnostics (unchanged).
- `JOINT_*/tests/`: original local regression/unit tests, preserved with their relative import layout.
- `evidence/REFERENCE_FREE/`: small national source-only aggregate tables (no NOAA labels).
- `evidence/EVALUATION_ONLY/`: small retrospective signed-error summaries, never used by the predictor.
- `figures/`: publication/review figures.
- `next_step/e03_v33_alignment_evidence_grade.py`: **new, separate source-only support diagnostic**; no stage modifications.
- `tests/`: new evidence/checkpoint tests.
- `docs/PROVENANCE.json`: immutable source hashes and national report origins.

No raw hydrographs, event-profile caches, national result ZIPs, NOAA reference files, or `tmp_work/` artifacts are committed.

## Minimal verification (from repository root)

```bash
micromamba activate stage_estimator
python -m pytest -q \
  research/e03_joint_alignment/JOINT_RISING_WINDOWS_R1/tests \
  research/e03_joint_alignment/JOINT_SIGNAL_ALIGNMENT_AUDIT_R1/tests \
  research/e03_joint_alignment/tests
python research/e03_joint_alignment/verify_snapshot.py
```

## Continue with a measured improvement — no new stage rule

The next program grades **proximity to supported winning regions only**, not proximity to NOAA and not all supported regions. It reads exactly two NOAA-free archives:

```bash
python research/e03_joint_alignment/next_step/e03_v33_alignment_evidence_grade.py \
  --v33-zip tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip \
  --alignment-zip tmp_work/e03_JOINT_SIGNAL_ALIGNMENT_AUDIT_R1_NATIONAL_RESULTS.zip \
  --output tmp_work/e03_v33_ALIGNMENT_EVIDENCE_GRADE_R1
```

Outputs are not intended for Git commits. Do not promote evidence grades into confidence probabilities or use them to alter V33 without independent validation.

## Terminology and safeguards

The first derivative is **stage-rise rate** (ft/h), not water-particle or discharge velocity. The exploratory cumulative-positive second metric is cumulative positive **change in rise rate**, not necessarily instantaneous acceleration in ft/h². NOAA Action Stage is an operational threshold, not an independently measured bankfull elevation. A recurrent hydrodynamic stage is a research proxy only.
