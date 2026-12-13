# Post-0.3.1 hydrological research: verified findings (13 December 2026)

**Research-only evidence index and release decision.** The published `usgs-action-stage-estimator==0.3.1` and `usgs-stage-peaks==0.3.1` remain unchanged. No machine learning is used. The project estimates a recurring gage height from observed significant rising limbs, statistical moments, stage-rise rates and signed stage acceleration. Action Stage must be inaccessible until candidate heights are frozen.

## Published software versus experimental H0

The current public `rising_limbs.estimate_station` and `estimate_frames` interfaces must be preserved. The README for version 0.3.1 documents the `OR_strict` significant-event rule (peak **or** rise rank above 0.75), verified detector provenance, stage derivatives and recurrent positive-signal neighborhoods.

**H0 is not that published default.** H0 is a *post-publication research comparator*: require observed rise >1 ft, rank peak height and paired rise within station, choose P80 of their geometric rank, apply pooled budget `4 × distinct P80 peak years`, then average selected event (start+peak)/2. Any future package integration must be explicitly opt-in and backward-compatible.

## Cohort, sources and controls

- National evaluation cohort: **3,163 previously screened stations**, not an untouched sample of all USGS sites.
- Original processed detector event inventory: **16,880,707 events** and **472,684 eligible >1-ft rises**.
- Significant-event populations: P70 **142,636**, P80 **95,865**, P90 **48,760**; P80 pooled cap4 **67,173**.
- P80 retained 39,592 known reference-crossing events; cap4 retained 36,100. Crossing labels were used **after** event selection for evaluation only.
- Original 0.3.1 Parquet data and station identifiers were preserved. No peaks were redetected.
- Signed error: **estimated stage minus Action Stage**, preferred **[-5,0) ft**. Always report full 1-ft bins, both tails, exact zero, min/max and no estimate; no station is omitted because of error.

## National full-record development results

| Post-publication method | Below -5 | In [-5,0) | Exactly zero | (0,+5] | Above +5 | No estimate |
|---|---:|---:|---:|---:|---:|---:|
| H0 P80 cap4 event midpoint | 597 | **2185** | 0 | 340 | 3 | 38 |
| H1 continuous stage moments | 585 | 2173 | 0 | 359 | 3 | 43 |
| H2 moments with derivative confirmation | 585 | 2176 | 0 | 361 | 3 | 38 |
| H3 locally refined derivative neighborhood | 585 | 2176 | 0 | 361 | 3 | 38 |
| R2-A full derivative ridge | 644 | 2109 | 6 | 361 | 5 | 38 |
| R2-A upper-stage shoulder | 566 | 2169 | 0 | 386 | 4 | 38 |
| R2-A stable upper shoulder | 575 | 2167 | 0 | 380 | 3 | 38 |
| R2-B physical-transition only | 667 | 1262 | 1 | 294 | 22 | 917 |
| R2-B guarded upper transition | 568 | 2137 | 1 | 415 | 4 | 38 |
| R2-B guarded both slowdown patterns | 592 | 2179 | 0 | 351 | 3 | 38 |
| R2-C equal-year stage | 652 | 2145 | 0 | 326 | 2 | 38 |
| R2-C annual median | 644 | 2174 | 0 | 302 | 5 | 38 |
| R2-C stability-gated annual stage | 603 | 2182 | 0 | 337 | 3 | 38 |
| R2-C stability-gated moment stage | 592 | 2179 | 0 | 351 | 3 | 38 |

Each row totals exactly 3,163. H0's error range is **-19.1966 to +7.1083 ft**. H0 is the best reported development target-count comparator in these RHTE variants. It is **not** a validated physical bankfull estimator or an independently evaluated new release.

The original Moments031/Windows031 exploratory experiments additionally found the P80 rate-only method at 2,027 target hits, P80 midpoint 2,152, capped half-ft rate-adjusted derivative windows 2,175, and un-gated continuous adjusted moment stage 2,206 (43 missing). The latter is an exploratory statistical control, not proof of dynamic recurrence or a tested replacement default.

## Signed derivative / possible bankfull physics

`dh/dt` is **stage-rise rate (ft/h), not streamflow velocity**; `d²h/dt²` is signed stage acceleration (ft/h²). R2-B distinguished lower stabilized positive rate (A) from continued slowdown (B) across **67,173 rises and 12,829,871 rate observations**. The dedicated five-station native Parquet gate matched all 25 saved physical outputs. However, the fixed stage of an earlier slowdown matched a later event within ±1 ft in **6,556 / 14,947 (43.86%)** comparisons, versus **7,333 / 14,947 (49.06%)** using the same fraction of the eventual rising limb. The same distance below crest matched 43.58%. Neither early transition concentration, crest spread, both pattern types, nor multi-year support reversed the result. **Do not interpret an observed slowdown as independently confirmed bankfull.**

## Chronological national experiment — corrected event-time separation

Previous R2-C early/later diagnostics reused full-record P80 selection, creating look-ahead. The subsequent `RHTE031_CHRONO_R1_review.zip` corrected that: it recomputed the eligible events, peak/rise ranks, P80 selection, pooled cap4, H0 stage and year-stability grade with **2019–2022 only**. Its 3,163 blind records and source digests were SHA-256 sealed; only afterward were **2023–2026** independently screened for stage-repeatability, then sealed; Action Stage was opened only for the final reference score.

Historical-only: **256,551 eligible; 52,641 P80; 35,372 capped**. Later-only: **216,133 eligible; 44,621 P80; 32,205 capped**. The 2026 year is incomplete.

| Historical grade | Stations | Below -5 | **[-5,0)** | Exact | (0,+5] | >+5 | Missing |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | **3163** | **580** | **2075** | 0 | **367** | **6** | **135** |
| A | 1334 | 222 | 986 | 0 | 126 | 0 | 0 |
| B | 929 | 171 | 644 | 0 | 113 | 1 | 0 |
| C | 765 | 187 | 445 | 0 | 128 | 5 | 0 |
| D | 135 | 0 | 0 | 0 | 0 | 0 | 135 |

**3,028 historical candidates; minimum error -19.885 ft, maximum +9.014 ft.** An independent pass verified seven saved file SHA-256 digests, complete 1-ft histogram total 3,028, national category sums and all grade outcomes; 16 portable tests passed.

Stage agreement against independently selected later-event H0 heights: **1,952 / 2,830 (69.0%)** within ±1 ft and **2,460 / 2,830 (86.9%)** within ±2 ft; 333 stations lacked evaluable later comparisons. By historical grade: **A 1,086/1,332 (81.5%)**, **B 633/909 (69.6%)**, **C 233/589 (39.6%)**. This is **later-stage consistency**, not closeness to Action Stage or confirmed bankfull. A/B/C are nonprobabilistic classifications confounded by observation count, record length and other station characteristics.

Do not call the difference between full-period H0 2,185 and historical-only H0 2,075 an algorithmic performance change: they use **different lengths of observed event history**. This is a chronological event split, not independent station-level validation; the 3,163-station cohort and methodological choices have been examined repeatedly.

## Reproducibility map

Audited post-publication archives: `Moments031_results.zip`, `Windows031_results.zip`, `Transitions031_review.zip`, `RHTE_031_R1_research.zip`, `RHTE031_native_national_review.zip`, `RHTE031_native_review_audit.zip`, `RHTE031_R2A_research.zip`, `RHTE031_R2B_research.zip`, `RHTE031_R2B_temporal_geometry_audit.zip`, `RHTE031_R2C_research.zip`, `RHTE031_R2C_forward_audit.zip`, and `RHTE031_CHRONO_R1_review.zip`. Keep large ZIPs/Parquet and NOAA scoring references **outside Git**. The comprehensive Word/Markdown project report dated 2026-12-13 includes the full methodology, figures, evidence inventory and limitations.

Chronological review archive SHA-256: `007e71370cb273433f3abb71edcfd6c7a384081ccb490d98eb5319698668fe51`.

## Decision / Git release gate

Keep Python distribution and default 0.3.1 behavior unchanged. Use this **review branch** to organize evidence, QA and optional research modules **without** merging a new prediction default. A prospective opt-in H0 or temporal quality grade might be appropriate later, subject to native-source replay, regression tests of the published API, full tail reporting, clean build/lint, and an untouched temporal or geographic evaluation. A draft PR is **not** a package publication, and this research offers no guarantee that a candidate lies below an official operational threshold.
