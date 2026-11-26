"""Execution safety contracts; no NOAA labels or national input files required."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def runner():
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts/run_national_e03_recurrent_stage.py"
    )
    spec = importlib.util.spec_from_file_location("_runner_resume_tests", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def candidate(runner, status="candidate"):
    data = {key: None for key in runner.REQUIRED_RESULT_FIELDS}
    data.update(
        {
            "methodology_version": runner.METHODOLOGY_VERSION,
            "state": "IOWA",
            "site_id": "05451700",
            "width_rule": "p50",
            "derivative_quantile": 0.5,
            "height_gate": "top3",
            "score_rule": "recurrence_intensity",
            "status": status,
            "estimated_stage_ft": 4.25 if status == "candidate" else None,
            "selected_rank": 2 if status == "candidate" else None,
            "joint_events": 3 if status == "candidate" else 0,
            "events_exposed_at_height": 5,
            "eligible_events": 8,
            "events_with_windows": 5,
            "window_width_ft": 1.4,
            "windows": 20,
            "regions": 8,
            "concentrations": 3,
            "considered": 3,
            "R": 0.75,
            "I": 0.8,
            "F": 0.6,
            "selection_score": 0.6,
            "first_value_ft_hr_median": 2.0,
            "second_value_ft_hr_median": 1.0,
            "first_threshold_ft_hr": 1.0,
            "second_threshold_ft_hr": 0.5,
        }
    )
    return data


@pytest.fixture
def station(tmp_path, runner, monkeypatch):
    p00 = tmp_path / "p00"
    directory = p00 / "IOWA/05451700"
    directory.mkdir(parents=True)
    for name in runner.INPUT_NAMES:
        (directory / name).write_bytes(b"input version A")
    output = tmp_path / "output"
    calls = []
    expected = candidate(runner)
    implementation = {"code": "unchanged", "runtime": "test"}

    def calculate(*args):
        calls.append(args)
        return expected.copy()

    monkeypatch.setattr(
        runner, "implementation_fingerprint", lambda: implementation.copy()
    )
    monkeypatch.setattr(runner, "process_station", calculate)

    def invoke(resume=True):
        return runner.checked_station(
            "IOWA", "05451700", p00, output, implementation, resume=resume
        )

    return SimpleNamespace(
        p00=p00,
        directory=directory,
        output=output,
        calls=calls,
        expected=expected,
        implementation=implementation,
        invoke=invoke,
        result=output / "IOWA/05451700/result.json",
        error=output / "IOWA/05451700/error.json",
    )


def read(path):
    return json.loads(path.read_text())


def test_first_run_then_identical_resume(runner, station):
    assert station.invoke() == "processed"
    saved = read(station.result)
    assert {
        key: value for key, value in saved.items() if key != "_resume"
    } == station.expected
    assert saved["_resume"]["result_sha256"] == runner.json_digest(station.expected)
    assert station.invoke() == "reused"
    assert len(station.calls) == 1


@pytest.mark.parametrize(
    "filename", ["peak_candidates.parquet", "filtered_stage.parquet"]
)
def test_changed_bytes_with_same_length_and_mtime_recompute(station, filename):
    station.invoke()
    path = station.directory / filename
    before = path.stat()
    path.write_bytes(b"input version B")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_size == before.st_size
    assert station.invoke() == "processed"
    assert len(station.calls) == 2
    assert len(list((station.result.parent / "_history").glob("*_result.json"))) == 1


def test_forced_run_archives_previous(station):
    station.invoke()
    assert station.invoke(resume=False) == "processed"
    assert len(station.calls) == 2


@pytest.mark.parametrize(
    "status", ["no_eligible_events", "no_valid_windows", "no_concentrations"]
)
def test_legitimate_missing_evidence_is_reusable(runner, station, status):
    station.expected.update(candidate(runner, status))
    station.invoke()
    assert read(station.result)["estimated_stage_ft"] is None
    assert station.invoke() == "reused"
    assert len(station.calls) == 1


@pytest.mark.parametrize(
    "status", ["invalid_input", "event_processing_failed", "no_candidate", "failed"]
)
def test_failure_status_is_not_saved_as_reusable_success(station, status):
    station.expected["status"] = status
    for _ in range(2):
        with pytest.raises(ValueError, match="Non-reusable"):
            station.invoke()
        assert not station.result.exists()
        assert read(station.error)["estimator_result"]["status"] == status
    assert len(station.calls) == 2


def test_legacy_result_has_to_be_recomputed(runner, station):
    runner.atomic_json(station.result, station.expected)
    assert station.invoke() == "processed"
    assert "_resume" in read(station.result)


@pytest.mark.parametrize("contents", ["{broken json", "[]", "null"])
def test_corrupt_json_is_recomputed(station, contents):
    station.result.parent.mkdir(parents=True)
    station.result.write_text(contents)
    assert station.invoke() == "processed"
    archived = list((station.result.parent / "_history").glob("*_result.json"))
    assert len(archived) == 1
    assert archived[0].read_text() == contents


def test_payload_tampering_is_detected(runner, station):
    station.invoke()
    saved = read(station.result)
    saved["estimated_stage_ft"] = 99.0
    runner.atomic_json(station.result, saved)
    assert station.invoke() == "processed"
    assert read(station.result)["estimated_stage_ft"] == 4.25


@pytest.mark.parametrize(
    "field,value",
    [("state", "OTHER"), ("site_id", "00000000"), ("methodology_version", "older")],
)
def test_wrong_identity_even_with_updated_digest_is_recomputed(
    runner, station, field, value
):
    station.invoke()
    saved = read(station.result)
    metadata = saved.pop("_resume")
    saved[field] = value
    metadata["result_sha256"] = runner.json_digest(saved)
    runner.atomic_json(station.result, {**saved, "_resume": metadata})
    assert station.invoke() == "processed"


@pytest.mark.parametrize("field,value", [("code", "changed"), ("runtime", "changed")])
def test_changed_implementation_context_recomputes(station, field, value):
    station.invoke()
    station.implementation[field] = value
    assert station.invoke() == "processed"
    assert len(station.calls) == 2


def test_changed_protocol_recomputes(runner, station):
    station.invoke()
    saved = read(station.result)
    saved["_resume"]["checkpoint_version"] = "older"
    runner.atomic_json(station.result, saved)
    assert station.invoke() == "processed"


def test_error_marker_blocks_reuse_and_is_archived(runner, station):
    station.invoke()
    runner.atomic_json(station.error, {"status": "failed"})
    assert station.invoke() == "processed"
    assert not station.error.exists()
    assert list((station.result.parent / "_history").glob("*_error.json"))


def test_missing_input_invalidates_old_result(station):
    station.invoke()
    (station.directory / "filtered_stage.parquet").unlink()
    with pytest.raises(FileNotFoundError):
        station.invoke()
    assert not station.result.exists()
    assert station.error.exists()
    assert len(station.calls) == 1


def test_write_during_calculation_is_not_published(runner, station, monkeypatch):
    station.invoke()

    def changing(*args):
        (station.directory / "filtered_stage.parquet").write_bytes(
            b"changed during run"
        )
        return station.expected.copy()

    monkeypatch.setattr(runner, "process_station", changing)
    with pytest.raises(RuntimeError, match="input changed"):
        station.invoke(resume=False)
    assert not station.result.exists()
    assert read(station.error)["status"] == "failed"
    assert list((station.result.parent / "_history").glob("*_result.json"))


def test_implementation_change_during_calculation_is_not_published(
    runner, station, monkeypatch
):
    def changing(*args):
        monkeypatch.setattr(
            runner, "implementation_fingerprint", lambda: {"changed": True}
        )
        return station.expected.copy()

    monkeypatch.setattr(runner, "process_station", changing)
    with pytest.raises(RuntimeError, match="Implementation/runtime changed"):
        station.invoke()
    assert not station.result.exists()


def test_exception_retries_instead_of_reusing_old_result(runner, station, monkeypatch):
    station.invoke()

    def failing(*args):
        raise RuntimeError("deliberate test failure")

    monkeypatch.setattr(runner, "process_station", failing)
    with pytest.raises(RuntimeError, match="deliberate"):
        station.invoke(resume=False)
    assert not station.result.exists()
    assert station.error.exists()
    monkeypatch.setattr(
        runner, "process_station", lambda *args: station.expected.copy()
    )
    assert station.invoke() == "processed"
    assert not station.error.exists()


@pytest.mark.parametrize("bad_stage", [None, float("nan"), float("inf"), True])
def test_invalid_candidate_stage_is_not_reusable(station, bad_stage):
    station.expected["estimated_stage_ft"] = bad_stage
    with pytest.raises(ValueError, match="invalid stage"):
        station.invoke()
    assert not station.result.exists()


def test_incomplete_result_is_not_success(station):
    del station.expected["I"]
    with pytest.raises(ValueError, match="Incomplete"):
        station.invoke()
    assert not station.result.exists()


def test_atomic_replace_failure_preserves_old_bytes_and_cleans_temporary(
    runner, tmp_path, monkeypatch
):
    path = tmp_path / "result.json"
    path.write_text('{"original":true}')

    def failed_replace(*args):
        raise OSError("simulated rename failure")

    monkeypatch.setattr(runner.os, "replace", failed_replace)
    with pytest.raises(OSError, match="simulated"):
        runner.atomic_json(path, {"new": True})
    assert path.read_text() == '{"original":true}'
    assert not list(tmp_path.glob(".*.tmp"))


def test_fingerprint_rejects_write_during_hash(runner, tmp_path, monkeypatch):
    path = tmp_path / "input"
    path.write_bytes(b"before")
    real_sha = runner.hashlib.sha256

    class ChangingDigest:
        def __init__(self):
            self.digest = real_sha()

        def update(self, data):
            self.digest.update(data)
            path.write_bytes(b"after!")

        def hexdigest(self):
            return self.digest.hexdigest()

    monkeypatch.setattr(runner.hashlib, "sha256", ChangingDigest)
    with pytest.raises(RuntimeError, match="changed while hashing"):
        runner.fingerprint_file(path)


def test_output_lock_rejects_second_writer_and_releases(runner, tmp_path):
    with (
        runner.output_lock(tmp_path),
        pytest.raises(RuntimeError, match="Another"),
        runner.output_lock(tmp_path),
    ):
        pytest.fail("second writer entered")
    with runner.output_lock(tmp_path):
        pass


def arguments(station, **changes):
    data = dict(
        p00=station.p00,
        output=station.output,
        state=None,
        site=None,
        limit=None,
        resume=True,
        fail_fast=False,
    )
    data.update(changes)
    return SimpleNamespace(**data)


def test_national_report_counts_reused_stations(runner, station):
    assert runner.run(arguments(station)) == 0
    assert runner.run(arguments(station)) == 0
    report = read(station.output / "run_status.json")
    assert report["status"] == "complete"
    assert report["reused"] == 1
    assert report["processed"] == report["failed"] == 0


def test_missing_stage_is_reported_not_silently_omitted(runner, station):
    (station.directory / "filtered_stage.parquet").unlink()
    assert runner.discover_sites(station.p00) == [("IOWA", "05451700")]
    assert runner.run(arguments(station)) == 2
    report = read(station.output / "run_status.json")
    assert report["scheduled"] == report["failed"] == 1
    assert report["status"] == "failed"


def test_fail_fast_records_not_attempted(runner, station):
    second = station.p00 / "IOWA/99999999"
    second.mkdir(parents=True)
    (second / "peak_candidates.parquet").write_bytes(b"test")
    (station.directory / "filtered_stage.parquet").unlink()
    assert runner.run(arguments(station, fail_fast=True)) == 2
    report = read(station.output / "run_status.json")
    assert report["scheduled"] == 2
    assert report["failed"] == 1
    assert report["not_attempted"] == 1


def test_cli_propagates_failure_exit_code(runner, station):
    (station.directory / "filtered_stage.parquet").unlink()
    assert (
        runner.main(["--p00", str(station.p00), "--output", str(station.output)]) == 2
    )


@pytest.mark.parametrize("limit", [0, -1])
def test_nonpositive_limit_is_rejected(runner, station, limit):
    with pytest.raises(ValueError, match="positive"):
        runner.run(arguments(station, limit=limit))


def test_actual_estimator_payload_is_unchanged(runner, station, monkeypatch):
    """Real traversal/recurrence/selection; parquet I/O replaced by in-memory frames."""
    stages = []
    events = []
    for index, rise in enumerate([3.0, 3.4, 4.0, 4.6, 5.0, 5.4, 6.0, 6.5]):
        times = pd.date_range(
            f"2024-01-{index + 1:02d}", periods=8, freq="15min", tz="UTC"
        )
        heights = np.array([0.0, 0.05, 0.1, 0.2, 0.35, 0.55, 0.78, 1.0]) * rise
        stages.append(
            pd.DataFrame({"datetime": times, "Stage_ft": heights, "segment_id": index})
        )
        events.append(
            {
                "segment_id": index,
                "date_start": times[0],
                "date_peak": times[-1],
                "flow_start": heights[0],
                "flow_peak": heights[-1],
                "candidate_type": "detected_event",
            }
        )
    stage_frame = pd.concat(stages, ignore_index=True)
    event_frame = pd.DataFrame(events)

    def fake_parquet(path, columns):
        data = (
            event_frame if Path(path).name == "peak_candidates.parquet" else stage_frame
        )
        return data[columns].copy()

    monkeypatch.setattr(pd, "read_parquet", fake_parquet)
    direct = runner.clean(
        runner.estimate_recurrent_stage(
            station.directory / "peak_candidates.parquet",
            station.directory / "filtered_stage.parquet",
            state="IOWA",
            site_id="05451700",
        )
    )
    assert direct["status"] == "candidate"

    def real_station(state, site_id, p00):
        directory = p00 / state / site_id
        return runner.estimate_recurrent_stage(
            directory / "peak_candidates.parquet",
            directory / "filtered_stage.parquet",
            state=state,
            site_id=site_id,
        )

    monkeypatch.setattr(runner, "process_station", real_station)
    assert station.invoke() == "processed"
    saved = read(station.result)
    saved.pop("_resume")
    assert saved == direct
    assert station.invoke() == "reused"


def test_real_implementation_fingerprint_includes_sources_and_runtime(runner):
    context = runner.implementation_fingerprint()
    assert context["checkpoint_version"] == runner.CHECKPOINT_VERSION
    assert context["methodology_version"] == runner.METHODOLOGY_VERSION
    assert set(context["source_sha256"]) == {
        "run_national_e03_recurrent_stage.py",
        "e03_recurrence.py",
        "e03_recurrent_stage.py",
    }
    assert all(len(value) == 64 for value in context["source_sha256"].values())
    assert set(context["runtime"]) == {"python", "numpy", "pandas", "pyarrow"}


def test_candidate_counts_must_be_valid(station):
    station.expected["joint_events"] = 1
    with pytest.raises(ValueError, match="invalid stage/support/rank"):
        station.invoke()
    assert not station.result.exists()
