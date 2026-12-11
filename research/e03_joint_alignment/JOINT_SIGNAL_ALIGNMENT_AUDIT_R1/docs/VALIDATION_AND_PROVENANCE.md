# Methods, validation, safeguards

Source calculation is always `REFERENCE_FREE`, evaluation is always `EVALUATION_ONLY`.

- Does not recalculate any source 1-ft derivatives or modify any historical source ZIPs.
- Reuses exactly V32 adaptive P75 selected floods with their water-year IDs and the same first/second signal thresholds of the original R1.
- Reads *original stage windows* and their full lower/upper stage boundaries. Upper 75% requires the full 1-ft window to lie in the event's upper stage-rise band.
- Unions overlapping high-signal windows **per independent event**, then intersects first/second intervals in that same event (with >0 material width) before building exact continuous supported stage atoms across events.
- Compares exact continuous stage intervals against binned stage support, separating true-overlap binning from broad same-bin co-presence. Tests a half-foot shift of the 1-ft grid. Never describes same-bin co-presence as simultaneously high derivatives at a precise stage.
- Recurrence denominator is the number of selected processed events whose rising stage range intersects the candidate atom or bin, including events with no high-signal window there; this avoids denominator inflation by dropping eligible exposure events.
- Ranks candidates by distinct supporting events, fraction of physically exposed events, then stage, with ≥3 events / ≥2 years. **Exploratory stage candidates**, not an approved estimate.
- Refuses any expected per-station V32/R1 key mismatch, window geometry/threshold regression mismatch, output checksum mismatch, processing errors, or non-3717 completeness for final canonical evaluation.
- Site IDs must remain text to preserve leading zeroes.
- Comparison uses predeclared full 3,163 strict eligibility stations, and retains the actual count of missing predictions; error = estimate − NOAA Action Stage in ft.

**Known limitation:** A 0.01-ft positive overlap can be narrow relative to the station's measurement precision. One should report the interval width and perform a reference-free robustness review before treating this as physically meaningful. The one-foot bin is a spatial tolerance sensitivity experiment, not proof of flood bankfull stage.
