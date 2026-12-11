# E03-R1 Joint original-window technical contract

## Scientific question

Test whether discarding low-rising-stage original complete 1-ft windows, while preserving flood membership and derivative scores, shifts the most recurrent **joint** stage-rate/positive-rate-change response upward and reduces the retrospective negative tail. This is not a bankfull-stage detector by itself.

## Reused original data

- Frozen V32 result ZIP: `REFERENCE_FREE/03_selected_event_membership.csv.gz` (variant `adaptive_p75_floor2`, processed events only).
- Per-station original windows: `E03/v32_adaptive_signed_r2_national/stations/STATE/SITE/08_original_complete_1ft_windows.csv.gz`.
- Original-window QC ZIP: fully-contained windows and distinct event/year counts for `all_0_100`, `upper75_25_100`. All eligible station-band counts are checked against this independently calculated audit.
- Canonical reference audit ZIP: `EVALUATION_ONLY/01_station_eligibility_and_errors.csv.gz`, never opened by the predictor.

## Physical exposure and opportunity

At stage height h, **physical exposure** is the number of independent selected, processed flood events with `start_ft <= h <= peak_ft`. **Window exposure** is the number with one or more valid, fully contained original 1-ft windows whose `[lower_ft, upper_ft]` interval contains h. This latter denominator is used for the Wilson recurrence lower bound. Both are recorded. Only independent events count as recurrence observations.

## Strong signal requirements

Compute one maximum observed 1-ft window first-derivative score and one maximum original 1-ft cumulative positive second score per independent flood from the original 0–100% band. The station's threshold for each signal is the median across the event-level maxima, not across correlated windows. Both station thresholds must be finite and strictly positive. A stage h has an event-level joint vote when a covering window is at or above the first threshold AND a (possibly different) covering window is at or above the second threshold. If the same covering window satisfies both, `same_window_joint` is also true.

Stage levels are sampled on a 0.5-ft absolute-stage grid (fixed in advance). Every stage-level event contributes at most one joint vote, irrespective of the number of overlapping source windows. Empty/no-threshold/no-recurrence categories yield an explicit abstention.

The stage selection uses most independent supporting events, then Wilson lower bound for recurrence among events with a valid window at that height, then median `min(max_first / first_threshold, max_second / second_threshold)`, then highest stage. At least three supporting events in two water years required.

## Limits

These signal thresholds are research hypotheses, not empirically optimized hydrological thresholds. The original V32 cumulative-positive second score has units ft/h (positive increments in stage-rise rate), not universally acceleration ft/h². A stage crossing percentile is a fraction of an event's **total stage rise**, not time elapsed or flood exceedance probability.

This is a new original-window recurrent joint-dynamics candidate. It cannot be called an improvement merely because upper-band window exposure remains high. National validation must report missing predictions, signed-error distribution, historic NOAA crossing eligibility and datum exclusions. The band was motivated by results seen on this cohort; a new independent validation would be needed before production use.
