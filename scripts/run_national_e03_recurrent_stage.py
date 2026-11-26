#!/usr/bin/env python3
"""Run frozen V15 with input-verified, failure-aware station checkpoints.

Only execution/provenance behavior lives here. The estimator is unchanged.
Input files must be quiescent while this runner executes. Before/after SHA256
and file-stat checks detect ordinary concurrent changes; they are not a
transactional snapshot or a lock on upstream data writers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import stat
import tempfile
import traceback
from contextlib import contextmanager
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from uuid import uuid4

import numpy as np

from usgs_action_stage_estimator import e03_recurrence, e03_recurrent_stage
from usgs_action_stage_estimator.e03_recurrent_stage import (
    METHODOLOGY_VERSION,
    estimate_recurrent_stage,
)

ROOT = Path.home() / "Documents/usgs_mrms_research"
P00 = ROOT / "outputs/national_stage_peaks_v031"
OUTPUT = ROOT / "outputs/action_stage_estimator/E03/recurrent_stage_v15_national"
CHECKPOINT_VERSION = "E03-RS-input-verified-resume-1"
INPUT_NAMES = ("peak_candidates.parquet", "filtered_stage.parquet")
REUSABLE_STATUSES = {
    "candidate",
    "no_eligible_events",
    "no_valid_windows",
    "no_concentrations",
}
REQUIRED_RESULT_FIELDS = {
    "methodology_version",
    "state",
    "site_id",
    "width_rule",
    "derivative_quantile",
    "height_gate",
    "score_rule",
    "status",
    "estimated_stage_ft",
    "selected_rank",
    "joint_events",
    "events_exposed_at_height",
    "eligible_events",
    "events_with_windows",
    "window_width_ft",
    "windows",
    "regions",
    "concentrations",
    "considered",
    "R",
    "I",
    "F",
    "selection_score",
    "first_value_ft_hr_median",
    "second_value_ft_hr_median",
    "first_threshold_ft_hr",
    "second_threshold_ft_hr",
}


def utc_now():
    return datetime.now(UTC).isoformat()


def clean(value):
    if isinstance(value, dict):
        return {str(key): clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(item) for item in value]
    if isinstance(value, (np.integer, np.bool_)):
        return value.item()
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    return value


def json_digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def atomic_json(path, data):
    """Publish a complete JSON file, never an in-place partial rewrite."""
    text = json.dumps(clean(data), indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def stat_identity(value):
    return (
        value.st_dev,
        value.st_ino,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def fingerprint_file(path):
    """Hash bytes and reject replacement/writes observed during the read."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError(f"Not a regular file: {path}")
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
        after = os.fstat(handle.fileno())
    if not stat_identity(before) == stat_identity(after) == stat_identity(path.stat()):
        raise RuntimeError(f"File changed while hashing: {path}")
    return {
        "sha256": digest.hexdigest(),
        "size_bytes": after.st_size,
        "mtime_ns": after.st_mtime_ns,
        "ctime_ns": after.st_ctime_ns,
    }


def input_fingerprints(p00, state, site_id):
    directory = p00 / state / site_id
    return {name: fingerprint_file(directory / name) for name in INPUT_NAMES}


def implementation_fingerprint():
    """Conservatively invalidate reuse when code or numerical runtime changes."""
    sources = (
        Path(__file__),
        Path(e03_recurrence.__file__),
        Path(e03_recurrent_stage.__file__),
    )
    runtime = {"python": platform.python_version()}
    for name in ("numpy", "pandas", "pyarrow"):
        try:
            runtime[name] = version(name)
        except PackageNotFoundError:
            runtime[name] = None
    return {
        "methodology_version": METHODOLOGY_VERSION,
        "checkpoint_version": CHECKPOINT_VERSION,
        "source_sha256": {p.name: fingerprint_file(p)["sha256"] for p in sources},
        "runtime": runtime,
    }


def validate_result(result, state, site_id):
    """Distinguish valid missing evidence from processing/schema failures."""
    if not isinstance(result, dict) or not result.keys() >= REQUIRED_RESULT_FIELDS:
        raise ValueError("Incomplete station result schema")
    expected = {
        "methodology_version": METHODOLOGY_VERSION,
        "state": state,
        "site_id": site_id,
        "width_rule": "p50",
        "derivative_quantile": 0.5,
        "height_gate": "top3",
        "score_rule": "recurrence_intensity",
    }
    if any(result.get(key) != value for key, value in expected.items()):
        raise ValueError("Station or methodology fields do not match")
    if result["status"] not in REUSABLE_STATUSES:
        raise ValueError(f"Non-reusable estimator status: {result['status']}")
    stage = result["estimated_stage_ft"]
    if result["status"] == "candidate":
        valid_stage = (
            isinstance(stage, (int, float))
            and not isinstance(stage, bool)
            and math.isfinite(stage)
        )
        valid_counts = (
            type(result["joint_events"]) is int
            and result["joint_events"] >= 2
            and type(result["selected_rank"]) is int
            and result["selected_rank"] >= 1
        )
        if not valid_stage or not valid_counts:
            raise ValueError("Candidate has invalid stage/support/rank")
    elif stage is not None or result["joint_events"] != 0:
        raise ValueError(
            "No-evidence result must have null stage and zero joint events"
        )


def resume_compatible(path, state, site_id, inputs, implementation):
    """Legacy, damaged, changed-input, or failed checkpoints are never reused."""
    try:
        existing = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(existing, dict):
            return False
        metadata = existing.pop("_resume", None)
        if not isinstance(metadata, dict):
            return False
        validate_result(existing, state, site_id)
        return (
            metadata.get("checkpoint_version") == CHECKPOINT_VERSION
            and metadata.get("inputs") == inputs
            and metadata.get("implementation") == implementation
            and metadata.get("result_sha256") == json_digest(existing)
        )
    except (OSError, ValueError, TypeError, KeyError):
        return False


def archive_previous(directory):
    """Retain superseded artifacts instead of leaving stale result.json active."""
    for name in ("result.json", "error.json"):
        source = directory / name
        if source.exists():
            history = directory / "_history"
            history.mkdir(parents=True, exist_ok=True)
            destination = history / f"{uuid4().hex}_{name}"
            os.replace(source, destination)


def process_station(state, site_id, p00):
    directory = p00 / state / site_id
    return estimate_recurrent_stage(
        directory / INPUT_NAMES[0],
        directory / INPUT_NAMES[1],
        state=state,
        site_id=site_id,
    )


def checked_station(state, site_id, p00, output, implementation, *, resume):
    """Called under output_lock; failures are recorded, then raised to the runner."""
    directory = output / state / site_id
    destination = directory / "result.json"
    inputs = None
    result = None
    try:
        if implementation_fingerprint() != implementation:
            raise RuntimeError("Implementation/runtime changed during this run")
        inputs = input_fingerprints(p00, state, site_id)
        if (
            resume
            and not (directory / "error.json").exists()
            and resume_compatible(destination, state, site_id, inputs, implementation)
        ):
            return "reused"
        archive_previous(directory)
        result = clean(process_station(state, site_id, p00))
        if input_fingerprints(p00, state, site_id) != inputs:
            raise RuntimeError("Station input changed during calculation")
        if implementation_fingerprint() != implementation:
            raise RuntimeError("Implementation/runtime changed during calculation")
        validate_result(result, state, site_id)
        metadata = {
            "checkpoint_version": CHECKPOINT_VERSION,
            "inputs": inputs,
            "implementation": implementation,
            "result_sha256": json_digest(result),
            "saved_utc": utc_now(),
        }
        atomic_json(destination, {**result, "_resume": metadata})
        return "processed"
    except Exception as exc:
        archive_previous(directory)
        atomic_json(
            directory / "error.json",
            {
                "methodology_version": METHODOLOGY_VERSION,
                "state": state,
                "site_id": site_id,
                "status": "failed",
                "error_type": type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
                "timestamp_utc": utc_now(),
                "inputs_before": inputs,
                "estimator_result": result,
            },
        )
        raise


@contextmanager
def output_lock(output):
    """One writer per output root on macOS/Unix; the OS releases a dead process's lock."""
    import fcntl

    output.mkdir(parents=True, exist_ok=True)
    with (output / ".recurrent_stage.lock").open("a+") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(
                "Another recurrent-stage runner owns this output"
            ) from exc
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def discover_sites(p00):
    # Include stations missing filtered_stage: record an error rather than omit them.
    return sorted(
        {
            (p.parent.parent.name, p.parent.name)
            for p in p00.glob("*/*/peak_candidates.parquet")
        }
    )


def run(args):
    p00 = args.p00.expanduser().resolve()
    output = args.output.expanduser().resolve()
    if not p00.is_dir():
        raise FileNotFoundError(p00)
    if args.limit is not None and args.limit < 1:
        raise ValueError("--limit must be positive")
    sites = discover_sites(p00)
    if args.state:
        sites = [pair for pair in sites if pair[0] == args.state]
    if args.site:
        sites = [pair for pair in sites if pair[1] == args.site]
    if args.limit is not None:
        sites = sites[: args.limit]
    if not sites:
        raise RuntimeError("No P00 stations selected")

    with output_lock(output):
        implementation = implementation_fingerprint()
        counts = {"processed": 0, "reused": 0, "failed": 0}
        report = {
            "status": "running",
            "started_utc": utc_now(),
            "scheduled": len(sites),
            "input_root": str(p00),
            "implementation": implementation,
        }
        atomic_json(output / "run_status.json", {**report, **counts})
        print(f"Methodology: {METHODOLOGY_VERSION}", flush=True)
        print(f"Stations scheduled: {len(sites)} | Output: {output}", flush=True)
        print("No NOAA/Action Stage reference is read.", flush=True)
        for index, (state, site_id) in enumerate(sites, 1):
            try:
                outcome = checked_station(
                    state, site_id, p00, output, implementation, resume=args.resume
                )
            except Exception as exc:
                outcome = "failed"
                print(
                    f"FAILED {state}/{site_id}: {type(exc).__name__}: {exc}", flush=True
                )
            counts[outcome] += 1
            if index % 25 == 0 or index == len(sites) or outcome == "failed":
                print(
                    f"[{index}/{len(sites)}] {state}/{site_id}: {outcome}; {counts}",
                    flush=True,
                )
            if outcome == "failed" and args.fail_fast:
                break
        report.update(
            {
                **counts,
                "not_attempted": len(sites) - sum(counts.values()),
                "status": "complete" if counts["failed"] == 0 else "failed",
                "finished_utc": utc_now(),
            }
        )
        atomic_json(output / "run_status.json", report)
        print("\n=== RECURRENT-STAGE SUMMARY ===", flush=True)
        print(
            json.dumps(
                {
                    key: report[key]
                    for key in (
                        "status",
                        "scheduled",
                        "processed",
                        "reused",
                        "failed",
                        "not_attempted",
                    )
                },
                indent=2,
            ),
            flush=True,
        )
        return 2 if counts["failed"] else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--p00", type=Path, default=P00)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--state")
    parser.add_argument("--site")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--fail-fast", action="store_true")
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
