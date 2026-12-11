# Common execution issues

Run all commands from repository root, not `tmp_work`. The downloaded ZIP goes into `tmp_work` before extraction.

If the controls stop at `QC full-window mismatch`: do not disable the QC; inspect original window cache and corresponding prior QC source (timestamps, event IDs, site codes). Upload the log and station traceback.

If it reports `Stale cached station output`: results came from a different script or frozen V32 ZIP. Keep originals and use a **new output directory** rather than overwriting. This is a provenance safeguard.

If `JOINT_WINDOW_AGGREGATE_OK` shows station errors: canonical evaluation will deliberately refuse to continue. The status file identifies the affected station. Do not count an error as a successful abstention.

The 123 sites without any selected adaptive-P75 floods do not have expected original window caches. They must still appear in the full 3,717-station output as `no_selected_events`.

If the signed-error summary is missing, make sure the canonical V33 audit ZIP exists in `tmp_work/e03_v33_CANONICAL_REAUDIT_RESULTS.zip` and that the reference-free 3,717-site aggregation was successful first.
