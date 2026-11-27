# Action Stage evaluation cohort: reference evidence and observed reach

**Registry version:** `action_stage_cohort_v1_20261126`
**Purpose:** identify an evidence-qualified research cohort without changing V15,
NOAA Action Stage values, observations, or the frozen original evaluation.

## Decision in one paragraph

There are **2 provisionally reference-supported gauges that also numerically
reached Action Stage** in the supplied record. There are **735 reviewed gauges
excluded from that provisional pilot or held pending additional evidence**.
There are **0 gauges certified for complete historical cross-provider reference
alignment** in the supplied evidence. These are different statements: a hold is
not a finding that a gauge is incompatible. The two-gauge pilot is too small and
too selected to support a national performance claim.

The detailed review covers **737 prospective labels**. The separate **3,717
original development gauges have not been re-audited under this policy**; they
remain in a separate pending inventory. The combined project scope is 4,454
unique station keys. This does not claim to cover every USGS gauge nationally.

## Tables

| File | Rows | Intended use |
| --- | ---: | --- |
| [01_included_provisional_reached.csv](tables/01_included_provisional_reached.csv) | 2 | Provisional pilot only; not a certified national validation sample. |
| [02_excluded_or_pending_reviewed.csv](tables/02_excluded_or_pending_reviewed.csv) | 735 | Reviewed gauges not admitted to the provisional pilot, with primary and overlapping reasons. |
| [03_all_reviewed_gauges.csv](tables/03_all_reviewed_gauges.csv) | 737 | Complete reviewed registry; no gauge is silently removed. |
| [04_certified_full_period.csv](tables/04_certified_full_period.csv) | 0 | Header-only, deliberately empty until evidence supports full-period certification. |
| [05_development_not_yet_audited.csv](tables/05_development_not_yet_audited.csv) | 3717 | Scope gap, not an incompatibility finding. |
| [06_project_scope_inventory.csv](tables/06_project_scope_inventory.csv) | 4454 | All known development and prospective station keys and their current disposition. |
| [07_reason_dictionary.csv](tables/07_reason_dictionary.csv) | 6 | Meaning of new primary/blocking reason codes and counts. |
| [08_reach_screen_metrics.csv](tables/08_reach_screen_metrics.csv) | 8 | Retrospective denominator sensitivity; not a new accuracy validation or an admission rule. |

**Station identifiers are text.** Keep leading zeros and the full 8-15 digit ID.
When opening a CSV in Excel, import `site_id` and `selected_parameter_code`
as Text. The companion review workbook stores the IDs as text already.

## Provisional included gauges

| USGS station | State | NWPS LID | Action Stage (ft) | Recorded maximum (ft) | Evidence and limitation |
| --- | --- | --- | ---: | ---: | --- |
| `01037050` | MAINE | BPRM1 | 11.00 | 13.11 | Selected series says "Feet above NAVD88, radar"; saved NOAA NAVD88 entry is zero. Tidal stream: keep as a separate domain control, not unqualified riverine evidence. Full historical mapping remains uncertified. |
| `12031000` | WASHINGTON | CRPW1 | 45.50 | 52.01 | Selected series says "NAVD 1988 as of 5/10/2018"; saved NOAA NAVD88 entry is zero; selected record starts in 2019. Full historical mapping remains uncertified. |

Both records start on 2019-01-01. Their selected record ends on 2026-10-04
at 23:54 UTC and 23:45 UTC, respectively; exact timestamps and frozen NOAA
retrieval dates are preserved in the CSVs. A documented reference-date statement
is evidence; it is not complete proof that every historical observation and the
later threshold snapshot remained aligned.

`provisional_inclusion=True` means a focused diagnostic pilot is permitted under
the stated limitations. `certified_inclusion=True` would mean the stricter
historical-reference criterion has also been satisfied. Currently no row has
that second flag set. Do not silently substitute the first flag for the second.

## Mutually exclusive primary reasons for the 735 withheld gauges

| Primary reason | Gauges | Interpretation |
| --- | ---: | --- |
| `RECORDED_MAX_BELOW_ACTION` | 147 | Recorded P00 maximum is numerically below the original threshold during the selected record. This is not an all-time "never flooded" claim, and unresolved datum differences can invalidate a physical interpretation. |
| `REFERENCE_LINK_UNRESOLVED` | 587 | Recorded maximum is at or above the threshold, but the selected-series-to-threshold numerical reference has not been established. |
| `KNOWN_OBSERVATION_QUALITY_HOLD` | 1 | COLORADO/07124410: known DRY-qualified events influence the existing inventory. This is an observation-quality hold, not a datum exclusion. |

Reasons can overlap. The primary reason follows a fixed priority: known quality
hold, unusable reach summary, numerical nonreach, unresolved reference, then
provisional inclusion. `blocking_reason_codes` and `source_reason_codes` preserve
all the additional concerns; primary-reason totals partition the population.
For example, many numerically nonreached stations also have unresolved
reference evidence. We are not interpreting their numerical nonreach as proof
that the river physically never attained the official threshold.

## Exact policy

1. Retain the recorded station identifiers, selected source key, source units,
   selected observation period, and frozen Action Stage snapshot.
2. Inherit the previous metadata-only direct-reference support. In the supplied
   evidence, two stations have explicit selected-series NAVD88 text and saved
   NOAA NAVD88 zero entries with matching IDs and feet units. This is provisional
   snapshot support, not final historical certification.
3. Keep the known observation-quality hold separate. The eight-case DRY pilot
   identified 22 affected eligible events at COLORADO/07124410; removing them in
   a temporary inventory left 15 eligible events and no concentration. No source
   data or frozen prediction is overwritten here.
4. Apply the user's observed-reach condition:

   `recorded_max_stage_ft >= action_stage_ft`

   Equality counts as reached. The maximum and reference must be finite, there
   must be observations, and minimum cannot exceed maximum. No 5-ft or 10-ft
   tolerance is used in this screen.
5. Require provisional direct-reference support, numerical reach, and no known
   quality hold for the provisional pilot. Separately require historical
   certification for the strict certified table, which remains empty.
6. Do **not** use V15/V22 estimates, their errors, target hits, or prediction
   availability to select membership. Missing estimates must remain in a
   cohort's coverage accounting.
7. Preserve tidal/coastal status and physical sublocation as separate domain
   concerns. NAVD88, MSL, or tidal wording alone is not an automatic exclusion.

Reach here means at least one recorded numeric value at or above the frozen
threshold, not a verified flood event, a crossing from below, a minimum duration,
or multiple independent exceedances. Maxima have not been recomputed after a
systematic qualifier/quality filter. We cannot label the 590 numerical reaches
as 590 proven physically comparable reaches. An already-high record also passes
this numerical condition; the below-minimum flag remains visible.

USGS parameter 00065 can report either local gage height or geodetic
water-surface elevation under its documented reporting options. Station altitude
is a monitoring-location attribute; equal station-altitude/NOAA datum numbers
alone do not establish how the observation series and threshold are encoded.
No datum conversion is performed by this registry.

## Reach filter and the earlier 329 outside-target results

The original comparison did not use an observed-reach exclusion. Applying the
numerical maximum condition alone gives the following **secondary retrospective
screen**, before reference or systematic quality certification:

| Metric | Original | Numerically reached only |
| --- | ---: | ---: |
| Labeled gauges | 737 | 590 |
| Evaluable frozen V15 estimates | 691 | 569 |
| Missing predictions | 46 | 21 |
| Target [-5,0) | 362 | 343 |
| Below -5 ft | 196 | 93 |
| Nonnegative | 133 | 133 |
| Above +5 ft | 29 | 29 |
| Outside strict [-5,0) | 329 | 226 |
| Within +/-5 ft | 466 | 447 |
| Minimum signed error (ft) | -1643.1125 | -16.3900 |
| Maximum signed error (ft) | 603.3450 | 603.3450 |
| MAE (ft) | 39.2531 | 4.6485 |

It removes 122 evaluated gauges: **103 outside-target estimates and 19 target
hits**, plus 25 labeled gauges lacking predictions. This is a population change,
not improved predictions. The equal-number metadata screen previously had
**137**, not 13, outside-target cases; after numerical reach it has 114 among
324 evaluable gauges. That heuristic is not adopted as a comparability rule.

The provisional two-case pilot has one below--5 result and one target result;
both are retained regardless of that outcome. Two cases cannot support tuning
or a national accuracy claim. The 737 cases have already been examined, so this
registry is post-hoc research curation, not a fresh independent validation.

## Clean package steps: unchanged V15

The installed scientific method remains `E03-RS-V15-p50-d50-top3-RI-v1`:

1. Read P00 detected rising events with `rise_ft > 1` and original observations.
2. Choose `max(1 ft, median eligible-event rise)` as the station traversal width.
3. Build complete rising-limb traversals using actual UTC observations; reject
   traversals using observation intervals longer than 60 minutes.
4. Calculate stage-rise rate and cumulative positive change in stage-rise rate
   (both validated traversal quantities are in ft/h; the latter is not the
   historical instantaneous second derivative in ft/h^2).
5. Apply strict station-wide P50 filters separately to those two metrics.
6. Union intervals within events; intersect first/second support within each
   event; count independent-event overlap across all interval boundaries.
7. Retain joint recurrence supported by at least two events; form local maxima
   or plateau concentrations.
8. Compute `R = joint_events / maximum_joint_events` and event-median joint
   percentile-rank intensity `I`; among the three highest-stage concentrations,
   maximize `R * I` with the frozen deterministic tie-breaking.
9. Only afterward attach reference-stage information for evaluation.

This registry attaches to step 9. It does not filter prediction inputs using
Action Stage, alter the V15 rule, clip predictions, or promise all estimates will
fall in [-5,0). A comparability policy cannot eliminate genuine estimator errors.

## Use and continued review

Use the two provisional cases as transparent reference-supported diagnostic
controls, with Maine stratified as tidal. Do not develop or claim a national
method solely on these two cases. Expand the cohort through independently
documented location/reference/epoch correspondence, not by choosing cases with
favorable errors. Keep the 587 reached-but-unresolved cases as the evidence
review queue. Keep the development gauges explicitly pending until reviewed.

To promote a case, record station + selected source + observation period +
threshold snapshot, independent evidence URLs/files, reference/zero/datum and
units on both sides, effective dates, location/sublocation correspondence, any
justified conversion and its uncertainty, quality review, decision and reviewer.
A zero-DRY pilot is not comprehensive observation-quality certification.

## Provenance and reproducibility

The evidence was read from the existing local research exports. No new station
values were obtained from a live API. `SOURCE_MANIFEST.json` binds the input
snapshots; `SHA256_TABLES.json` hashes the final tables. Eighteen focused policy
checks passed, including exact table regeneration and independence from
prediction/error fields. Helper code and minimized source inputs are included
in the downloadable review bundle, not installed into the package.

### CSV serialization maintenance

The repository CSV record terminators were normalized from CRLF to LF after
initial export. Parsing every table before and after normalization verified
identical headers, row order, station identifiers, field strings, decisions,
and numerical strings. No cohort policy, source value, prediction, or label was
changed. `SHA256_TABLES.json` describes the normalized repository bytes;
`SOURCE_MANIFEST.json` still describes the original evidence and is unchanged.

The original downloadable generator uses CRLF output. To reproduce the current
repository byte hashes from that generator, normalize record endings to LF and
verify parsed-field equality; alternatively, use `lineterminator="\n"` in its
CSV writer. The original archive and its checksums remain historical provenance.

Primary input archives:

- `reference_comparability_review_v1.zip`: metadata dispositions and unchanged
  737-station evaluation; all 23 listed member checksums verified.
- `reference_evidence_20261126T210600_530492Z.zip`: original stage-summary audit;
  prior replay verified all seven files and the 737 station summary records.
- `v22_nwps_action_stage_labels_r1.results.zip`: names and original Action Stage
  values; all 737 values matched, and the available-label file hash verified.
- `source_metadata_tables_20261126T220333_848540Z.results.zip`: selected-series
  metadata underpinning the preceding comparability review.
- `dry_event_ablation_20261126T225836_941279Z.results.zip`: eight-case quality
  pilot; no correction from that pilot is applied to this frozen registry.

Public interpretive references (consulted 2026-11-26):

- USGS WMA 2020.03, reporting water-surface elevation and local gage datum:
  https://water.usgs.gov/water-resources/memos/memo.php?id=4449
- USGS monitoring-location schema, altitude and vertical-datum definitions:
  https://api.waterdata.usgs.gov/ogcapi/v1/collections/monitoring-locations/schema?f=html

The per-row USGS URLs are convenient information links, not new frozen metadata
sources. Archived evidence paths and snapshot dates remain the basis of the
current decisions.

## Repository and release handling

Add only this documentation/data directory on a research branch. The installer
does not change `src/`, `scripts/`, tests, package version, CI, tags, PyPI, Zenodo,
or historical outputs. No new release is requested. Existing frozen benchmark
metrics and research archives stay intact. A cloud quality run may occur on push,
but this documentation addition is not a package publication.
