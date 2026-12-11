# Method, sources, and reproducibility contract

## Frozen method

- Historical events: reuse **V32 adaptive-P75 selected flood IDs**, event peaks/starts, water-year identifiers, and original UTC stage timestamps. No re-detection or resampling.
- Windows: original complete **1.0-ft** stage windows; retain only those fully inside the event's desired stage-rise fraction band (0–100% or 25–100%). Window center inclusion alone is insufficient.
- Strength: frozen R1 per-station signal thresholds for first stage-rise rate (ft/h) and cumulative positive change in rise rate (ft/h). No new derivative formula.
- Independence: merge overlapping high-signal windows *within each event* so multiple windows from the same flood count once. Require ≥3 independent floods and ≥2 distinct water years for a supported stage.
- Continuous method: take same-event first/second stage-interval intersections (≥0.01 ft positive width), then calculate independent-event recurrence on exact stage atoms. Denominator includes flood events physically exposed to that stage, including events without high-signal windows there.
- Alternative bins: 1-ft and shifted 1-ft bins aggregate the per-event intersections; same-bin co-presence does **not** prove simultaneous strong signals.
- NOAA: forbidden during prediction and event filtering; loaded only in a separate retrospective evaluation after source-only SHA-256 verification. NOAA Action Stage is an operational comparator, not a training feature.
- National scope: original 3,717-station development inventory, strict evaluated subset 3,163 stations, 123 stations with no selected V32 events retained as explicit no-prediction cases. Preserve all leading zeroes in USGS station IDs.

## Software and source identity

Exact released source files are preserved byte-for-byte under sibling `JOINT_RISING_WINDOWS_R1/` and `JOINT_SIGNAL_ALIGNMENT_AUDIT_R1/` directories. The original tests preserve the same sibling-relative import layout. See `PROVENANCE.json` for immutable input ZIP and code SHA-256 digests, signed-error summary provenance, and release date.

The original Mac `tmp_work/` runners may also exist locally; keeping an archival source copy here does not overwrite production scripts. If rerunning, use the wrapper `run_alignment_controls_mac.sh` from the repository root and the identical, frozen source ZIPs. Run scripts must not silently change NOAA-free estimator definitions.

## Interpretation and limits

The first stage derivative is stage-rise rate, not a measured streamflow velocity. The cumulative-positive second derivative score is a discrete exploratory signal, not automatically a physically calibrated signed acceleration. Overlap of stages does not guarantee temporal coincidence, and low overlap width can be within measurement resolution. A 1-ft bin is not a physically measured river cross-section transition. No coefficient, percentile cutoff, bin offset or allowable gap was fitted to the observed NOAA residuals in this audit.

This checkpoint contains only small audit tables, not the original national hydrographs or 3,717 station event files. A future fully independent validation requires genuine unseen reference evidence, not an arbitrary resplit of the repeatedly inspected 3,717 stations.
