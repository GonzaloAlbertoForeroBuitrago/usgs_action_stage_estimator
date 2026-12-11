# Decision record and next source-only improvement

## Closed findings

The 0.5-ft grid discretization loses some exact overlap, but exact same-stage joint recurrence itself is poorly supported across independent floods. Upper-band restriction further reduces second-derivative support. Even on common predicted stations, hard-joint models trail V33. **V33 remains unchanged**: `0.75 × V27 Coverage + 0.25 × V20 P75` with the frozen V27 fallback. The negative results above are retained rather than erased.

## Next test: proximity to existing V33 stage, never a new prediction

We can improve the **scientific explanation** of V33 without changing stage values. `next_step/e03_v33_alignment_evidence_grade.py` combines only the NOAA-free V33 stage with the NOAA-free *selected winning regions* of recurrent first rate, recurrent second rate, and exact same-event joint overlap. A **predeclared 1.0-ft stage-distance diagnostic** produces:

- **A**: a supported exact-joint region winner is within 1 ft of the frozen V33 stage;
- **B**: supported first-only and second-only winners are each within 1 ft (different floods may provide evidence; not a joint match);
- **C**: one supported derivative winner is within 1 ft;
- **D**: at least one supported winning region exists, but none is within 1 ft;
- **E**: no supported winning region in the saved selection;
- **Z**: V33 itself abstained.

These are **provisional descriptive groups**, not empirical confidence intervals or probabilities. The dataset includes only one *selected* region per derivative method; a D or E does not prove that all other recurrent regions are absent. The 1 ft distance is not an observed physical connection to NOAA Action Stage.

## Source-only diagnostic counts on the same 3,717 stations

| Grade group | Full rising limb | Upper 75% |
|---|---:|---:|
| A — near selected exact-joint winner | 295 | 124 |
| B — near both independent derivative winners | 345 | 514 |
| C — near one selected derivative winner | 1,101 | 1,312 |
| D — selected winners only elsewhere | 1,494 | 1,103 |
| E — no selected supported winner | 385 | 567 |
| Z — V33 abstained | 97 | 97 |

These counts are source-only and have not been shown to predict stage-error magnitude. The script leaves V33 predictions unchanged and never opens NOAA reference data.

## Decision gate for the next improvement

1. Freeze the grade calculation **before** comparing grades to NOAA reference errors. Report all stations, all grade groups, their sample sizes, and missingness; do not tune the 1-ft distance or promote high grades after seeing accuracy differences.
2. The next evaluation-only analysis may examine whether grades stratify historical absolute errors, preferred [−5,0), errors below −5, errors above +5, and abstention. It must explicitly disclose that this is still the same development cohort.
3. If grades do not separate errors reliably, stop: label them descriptions of derivative support rather than confidence. If they look useful, require a genuinely independent station/date cohort and independent supporting metadata before using grades to make operational decisions.
4. Do not add more rise-percentile filters, relax three-event/two-year support, or change V33's 75/25 weights from these existing NOAA residuals.

**Recommended next command after committing:**

```bash
python research/e03_joint_alignment/next_step/e03_v33_alignment_evidence_grade.py \
  --v33-zip tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip \
  --alignment-zip tmp_work/e03_JOINT_SIGNAL_ALIGNMENT_AUDIT_R1_NATIONAL_RESULTS.zip \
  --output tmp_work/e03_v33_ALIGNMENT_EVIDENCE_GRADE_R1
```

This is quick: no P00 event replay or original-window recalculation.
