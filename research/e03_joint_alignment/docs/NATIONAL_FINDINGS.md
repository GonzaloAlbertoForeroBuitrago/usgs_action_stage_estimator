# National results and principal research findings

**Checkpoint:** 2026-12-10. **Coverage:** 3,717 source stations; 3,163 fixed strict retrospective reference stations. **Design:** saved V32 adaptive-P75 events and original 1-ft derivative windows, 0–100% and fully contained 25–100% rising-limb bands, ≥3 independent events in ≥2 water years. **Status:** retrospective and exploratory, not unseen generalization.

## 1. Event exposure is not sufficient joint recurrence

Prior original-window QC processed 3,594 stations with window caches and found 3,414 stations meeting the minimum three-event/two-year **window availability** requirement in 25–100%, down from 3,424 for 0–100%. Yet the initial 0.5-ft grid joint selector supported only 149 stations in the upper band and 836 in the full band. This is a joint-intensity event-alignment bottleneck, not simply loss of original windows.

## 2. Exact versus gridded stage recurrence (3,717 stations)

| NOAA-free method | 0–100% rise: supported | 25–100% rise: supported | Meaning |
|---|---:|---:|---|
| Prior 0.5-ft gridded joint R1 | 836 | 149 | Sampled stage grid; may miss short real intersections |
| Exact continuous same-event overlap | **980** | **187** | Same-event strong first/second stages intersect by ≥0.01 ft |
| 1-ft bin of true overlap event intervals | 1,160 | 253 | Across events, true joint intervals fall somewhere within a common 1-ft bin |
| 1-ft bin shifted by 0.5 ft | 1,176 | 251 | Bin-origin sensitivity |
| First and second *co-present* in 1-ft bin | 1,284 | 280 | **Proximity only; no actual overlapping stage required** |

Exact continuous overlap rescues 144 net full-rise stations and 38 net upper-band stations over the previous 0.5-ft stage sampling. This is real but not a solution to the national coverage problem.

## 3. Separate derivative recurrence versus joint recurrence

| Evidence | Full rise | Upper 75% |
|---|---:|---:|
| First derivative independently recurrent | 3,190 | 2,927 |
| Second derivative independently recurrent | 3,089 | 2,055 |
| Both independently supported | **3,044** | **1,929** |
| Exact joint recurrence supported | **980** | **187** |
| Both separately supported but joint fails | 2,064 | 1,742 |
| Of those, nearest independently supported stage gap exactly 0 | 1,601 | 1,181 |

The zero gap is **geometric proximity between independently recurrent regions**, not evidence that the same flood events generated strong first and second responses simultaneously. Cutting the first quarter of each rising limb also removes a substantial amount of second-derivative support (3,089 → 2,055), which helps explain why the upper-band hard-joint rule fails to generalize.

## 4. Strict-cohort signed-error distribution (n=3,163; missing counted)

`error_ft = selected_stage_ft − NOAA_Action_Stage_ft`.

| Method | Valid | Missing | <−5 | Preferred [−5,0) | Exactly 0 | (0,+5] | >+5 | Within ±5 | Min ft | Max ft |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V27 Coverage | 3,120 | 43 | 537 | 2,089 | 6 | 440 | 48 | 2,535 | −24.655 | +17.415 |
| **V33 frozen 75/25** | **3,120** | **43** | **496** | **2,105** | **0** | **478** | **41** | **2,583** | **−24.309** | **+13.266** |
| First-only exact, full rise | 2,817 | 346 | 957 | 1,676 | 0 | 177 | 7 | 1,853 | −29.260 | +8.740 |
| Exact joint, full rise | 887 | 2,276 | 373 | 496 | 0 | 18 | 0 | 514 | −25.485 | +3.195 |
| Exact joint, upper 75% | 164 | 2,999 | 18 | 126 | 0 | 20 | 0 | 146 | −8.770 | +3.195 |
| Same 1-ft bin, upper 75% | 245 | 2,918 | 27 | 170 | 6 | 42 | 0 | 218 | −16.500 | +3.500 |

**Selection bias warning:** Lower maximum overestimation among the joint methods is not evidence of better national accuracy when 72–95% of strict stations receive no estimate.

For the 164 strict stations where upper-band exact joint and V33 *both* predict, V33 has 150 within ±5 ft and 131 preferred versus joint's 146 and 126; joint recovers 6 outside-to-inside, while it causes 10 regressions. **No justification for replacing V33.**

## 5. Data quality and scope

The national alignment archive contains **44,604 = 3,717 × 2 bands × 6 methods** source-only candidate rows and reports **zero station-processing errors**. Source-only vs evaluation-only outputs remain separate. The 3,163-station strict cohort derives from P00 crossing and datum review, and does not imply all included gage-zero elevations have independent verification. This is a repeatedly studied development dataset, **not** external validation.

## 6. Main decision

**Do not loosen event support merely to suppress abstentions. Do not enforce exact joint coincidence as a V33 acceptance rule.** Preserve frozen V33 and V27; use source-only first/second/joint diagnostics to explain the physical evidence and identify weakly supported cases. Any new stage-selection rule must be predeclared and evaluated independently.

Source tables and figures are stored in `../evidence` and `../figures`. Exact signed-error intervals and supporting-event counts can be recomputed from the frozen national result ZIP outside the Git repository.
