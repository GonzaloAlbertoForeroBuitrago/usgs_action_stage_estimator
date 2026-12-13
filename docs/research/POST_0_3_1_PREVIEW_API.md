# Experimental stage estimate: 0.3.2.dev0

**Status:** installable opt-in development API, NOT the package's published
0.3.1 default or an operational flood-warning estimate.

The published rising-limb selector based on the OR_strict event rule and the
derivative-interval recurrence remains available without modification.
The new explicit import is:

    from usgs_action_stage_estimator.experimental_stage import estimate_experimental_stage

    result = estimate_experimental_stage(
        verified_original_event_frame,
        from_utc="2019-01-01T00:00:00Z",
        until_utc="2023-01-01T00:00:00Z",
    )

The caller must independently verify original usgs-stage-peaks==0.3.1 source
provenance, source observations, station datum and unique event linkage. The
input is a pandas DataFrame with event_row, date_peak (UTC-compatible),
flow_start, flow_peak, and rise_observed_usable. Unlike the default package
method, this option only calculates the P80/cap4 statistical H0 baseline;
it does not compute stage-rise rate, acceleration or physical bankfull.

**Blind algorithm:** first isolate the specified UTC history; exclude unusable
or at-most-1-ft rises; rank peak stage and paired rise within that history;
take P80 of the geometric rank; cap at four events per distinct selected
peak year using a deterministic reranking; average selected event
(start+peak)/2 values in feet. A minimum of two capped events is required.

**Temporal evidence grade:** A means at least 4 selected years, at least
2-ft peak-stage spread, and both split-half and leave-one-year-out midpoint
differences <=1 ft. B means at least 3 years with the two differences <=2 ft.
C means insufficiently stable or sparse years, D means no estimate. The grade
is descriptive, uncalibrated, and **not** a probability of being below Action
Stage. The grade never changes H0 height.

No Action Stage, reference label, earlier candidate or signed error is an
accepted input. Stage comparison, when available, is a separate post-seal
evaluation procedure. Never clip or shift predictions to meet the reference
band. The preferred evaluation is [-5, 0) ft signed error, while all 1-ft
bins, extrema, >+5-ft errors and abstentions must be preserved.

The stage estimator is tested for chronological isolation and parity with
the post-0.3.1 research implementation, but the new 0.3.2.dev0 package
integration requires a fresh native Parquet replay and independent
scientific review before any stable release.

For the complete development experiment history and negative results see
POST_0_3_1_FINDINGS_2026_12_13.md.
