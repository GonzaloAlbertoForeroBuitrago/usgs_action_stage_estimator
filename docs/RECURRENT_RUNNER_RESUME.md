# Recurrent V15 runner: verified resume contract

This is an execution-safety change after the Ruff refactor (`5487278`), not a
new estimator. `e03_recurrence.py`, `e03_recurrent_stage.py`, the methodology
identifier, package version, and the published `v0.2.0` tag remain unchanged.

## Reuse requires evidence, not just the station name

For each station, the runner hashes both `peak_candidates.parquet` and
`filtered_stage.parquet` with SHA256. It records their sizes and nanosecond
modification/change timestamps as well. It compares those inputs before and
after calculation. File-descriptor/path identity checks also detect ordinary
replacement or writes during a hash read. Touching or rewriting a file may
therefore conservatively cause recomputation even if its contents are equal.

The `_resume` object in `result.json` binds the result to these input identities,
the checkpoint protocol, the exact recurrence/selector/runner source hashes,
and Python/NumPy/pandas/PyArrow versions. A canonical payload digest catches
accidental modification of a saved scientific result. This is an integrity
check, not authentication against someone rewriting both data and its digest.

The original scientific result fields remain unchanged; `_resume` is additive.

Only `candidate`, `no_eligible_events`, `no_valid_windows`, and
`no_concentrations` are reusable. Missing evidence is not a processing error.
`invalid_input`, `event_processing_failed`, `no_candidate`, unknown statuses,
malformed JSON, missing result fields, or mismatched identities are not reused.

## Existing outputs and failures

A legacy result without `_resume` is not retroactively certified. It is
recomputed if that output directory is explicitly used. A superseded
`result.json` or `error.json` is retained under the station's `_history/`
directory before a new calculation. On failure there is no stale current
`result.json`; diagnostic details are written to `error.json` and retried on
the next invocation. Nothing in the external frozen research archives is
edited automatically.

The runner counts errors even when the estimator returns an error status instead
of raising. Any station failure makes the overall command exit with code 2.
`run_status.json` distinguishes processed, reused, failed, and not-attempted
stations. `--fail-fast` stops after recording the first failure. Stations with
peak-candidate input but missing stage input are recorded as failures rather
than silently omitted. Discovery is still based on peak-candidate files; it
cannot discover a station having no such file at all.

## Write and concurrency safety

Each JSON save uses a unique temporary file in the destination directory,
flushes/fsyncs it, and atomically replaces the destination. A macOS/Unix advisory
lock permits only one cooperating runner to write to an output root. The lock
is released by the OS on process exit; the empty lock file can remain present.

The lock protects outputs, not upstream data writers. P00 inputs must be
quiescent during a run. Before/after checks detect ordinary changes but cannot
provide a transactional snapshot against arbitrary concurrent writers or edits
after the final check. Run on stable local data and do not edit source code or
upgrade numerical dependencies while the process is active. Checkpoint files
are not a backup against hardware/power failure.

## Testing scope

The new tests exercise resume decisions, changed bytes with preserved size and
mtime, legitimate no-estimate statuses, failure retries, payload corruption,
legacy records, stale-output archival, atomic-write failure, concurrent writers,
exit codes, and a real estimator calculation with in-memory parquet-reader
fixtures. The fixtures test execution behavior and are not national observations.

The temporary integration helper also supports a six-control-station pilot
against the unchanged frozen V15 selections: fresh results must match the
frozen reference-free scientific fields, and an immediate second run must reuse
all six without recomputation. Pilot files go only under `tmp_work/`.

No new national accuracy claim follows from this operational patch.
