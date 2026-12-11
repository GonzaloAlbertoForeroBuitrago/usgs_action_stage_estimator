# V33 retrospective national decision — frozen comparison

The main development inventory comprises 3,717 USGS stations with station-matched reference evidence. The final P00 historical-reach + explicit-datum-screened **strict retrospective** cohort contains 3,163 stations, including all 43 cases lacking a V33 prediction.

| Criterion | V27 Coverage | Frozen V33 | Final upper-ridge challenger |
|---|---:|---:|---:|
| Strict cohort | 3163 | 3163 | 3163 |
| Valid stage predictions | 3120 | 3120 | 3120 |
| Missing | 43 | 43 | 43 |
| Preferred [−5,0) ft | 2089 | **2105** | 2055 |
| Within ±5 ft | 2535 | **2583** | 2586 |
| Below −5 ft | 537 | **496** | 482 |
| Above +5 ft | 48 | **41** | 52 |
| Signed-error minimum (ft) | −24.655 | **−24.30875** | −24.30875 |
| Signed-error maximum (ft) | +17.415 | **+13.26625** | +13.26625 |

The upper-ridge challenger gained 3 stations within ±5 ft but lost 50 preferred predictions and increased overestimations >+5 ft by 11. It was rejected under the predeclared decision gate; **retain frozen V33** and V27 as benchmark. This is **retrospective** model selection on a repeatedly studied cohort and not a claim of external generalization.

## Eligibility cautions

Prior broader P00 event-peak auditing recorded 444 sites whose detected event peaks did not reach NOAA; these are not proof of incorrect NOAA references. Datum-screening reported 101 explicitly flagged stations in the 3,717 reference cohort, with 400 strict included stations lacking independently verified gage-zero elevations. The 14 no-valid-original-window sites must remain visible. Cohort inclusion/exclusion counts use precedence rules; do not add these numbers as if mutually exclusive.

The full exact station-level evidence, one-foot signed-error histograms, source checksum and processing provenance are saved in previously frozen `tmp_work/` national ZIP archives. This Git release records compact verified tables, not all generated intermediate hydrographs.
