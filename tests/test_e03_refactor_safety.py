"""Behavior contracts for refactoring V15 without changing its science."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from usgs_action_stage_estimator import e03_recurrence as recurrence
from usgs_action_stage_estimator import e03_recurrent_stage as selector


def make_limb():
    return pd.DataFrame(
        {
            "datetime": pd.date_range("2024-01-01", periods=6, freq="15min", tz="UTC"),
            "Stage_ft": [0.0, 0.3, 0.9, 1.4, 2.4, 3.0],
            "segment_id": [1] * 6,
        }
    )


def make_event(limb):
    return pd.DataFrame(
        [
            {
                "event_id": "event-1",
                "segment_id": 1,
                "date_start": limb["datetime"].iloc[0],
                "date_peak": limb["datetime"].iloc[-1],
                "flow_start": float(limb["Stage_ft"].iloc[0]),
                "flow_peak": float(limb["Stage_ft"].iloc[-1]),
                "rise_ft": 3.0,
            }
        ]
    )


def candidates(heights, events, intensities):
    return pd.DataFrame(
        {
            "concentration_rank": range(1, len(heights) + 1),
            "height_ft": heights,
            "joint_events": events,
            "events_exposed_at_height": [20] * len(heights),
            "joint_intensity_at_stage_median": intensities,
            "first_value_ft_hr_median": [1.0] * len(heights),
            "second_value_ft_hr_median": [1.0] * len(heights),
        }
    )


def test_empty_coverage_has_status_and_neutral_reductions():
    windows, coverage = recurrence.build_station_windows(
        pd.DataFrame(), {}, "TEST", "00000001", 1.0
    )
    assert windows.empty
    assert coverage.empty
    assert "status" in coverage.columns
    assert int(coverage["status"].eq("complete").sum()) == 0
    assert not coverage["status"].eq("failed").any()


@pytest.mark.parametrize(
    "mode", ["complete", "missing_segment", "too_small", "no_window"]
)
def test_coverage_reductions_match_old_conditions(mode):
    limb = make_limb()
    events = make_event(limb)
    segments = {1: limb}
    width = 1.0
    if mode == "missing_segment":
        segments = {}
    elif mode == "too_small":
        width = 4.0
    elif mode == "no_window":
        limb["datetime"] = pd.date_range("2024-01-01", periods=6, freq="2h", tz="UTC")
        events = make_event(limb)
    _, coverage = recurrence.build_station_windows(
        events, segments, "TEST", "00000001", width
    )
    expected = {
        "complete": "complete",
        "missing_segment": "failed",
        "too_small": "rise_below_window_width",
        "no_window": "no_complete_window",
    }[mode]
    assert coverage["status"].tolist() == [expected]
    old_count = (
        int(coverage["status"].eq("complete").sum()) if not coverage.empty else 0
    )
    new_count = int(coverage["status"].eq("complete").sum())
    old_failed = bool(not coverage.empty and coverage["status"].eq("failed").any())
    new_failed = bool(coverage["status"].eq("failed").any())
    assert old_count == new_count
    assert old_failed == new_failed


def test_no_eligible_events_does_not_read_stage_file(monkeypatch):
    monkeypatch.setattr(recurrence, "load_events", lambda _: pd.DataFrame())

    def forbidden(*args):
        raise AssertionError("No stage read should occur for an empty event population")

    monkeypatch.setattr(recurrence, "load_segments", forbidden)
    result = recurrence.analyze_recurrence(
        "unused", "unused", state="TEST", site_id="00000001"
    )
    assert result["status"] == "no_eligible_events"


@pytest.mark.parametrize(
    "statuses, expected",
    [
        ([], "no_valid_windows"),
        (["failed"], "event_processing_failed"),
        (["complete", "failed"], "event_processing_failed"),
        (["no_complete_window"], "no_valid_windows"),
    ],
)
def test_analysis_keeps_failure_and_empty_window_statuses(
    monkeypatch, statuses, expected
):
    limb = make_limb()
    monkeypatch.setattr(recurrence, "load_events", lambda _: make_event(limb))
    monkeypatch.setattr(recurrence, "load_segments", lambda _: {1: limb.copy()})
    _, empty_coverage = recurrence.build_station_windows(
        pd.DataFrame(), {}, "TEST", "00000001", 1.0
    )
    coverage = empty_coverage.reindex(range(len(statuses))).copy()
    coverage["status"] = pd.Series(statuses, dtype="object")
    monkeypatch.setattr(
        recurrence,
        "build_station_windows",
        lambda *args: (pd.DataFrame(columns=recurrence.WINDOW_COLUMNS), coverage),
    )
    result = recurrence.analyze_recurrence(
        "unused", "unused", state="TEST", site_id="00000001"
    )
    assert result["status"] == expected
    assert result["events_with_windows"] == statuses.count("complete")


@pytest.mark.parametrize("problem", ["duplicate_time", "nonfinite_stage"])
def test_traversal_rejects_invalid_observations(problem):
    limb = make_limb()
    if problem == "duplicate_time":
        limb.loc[1, "datetime"] = limb.loc[0, "datetime"]
    else:
        limb.loc[2, "Stage_ft"] = np.nan
    with pytest.raises(ValueError, match="Invalid stage or time"):
        recurrence.make_traversal_windows(limb, "event-1", "TEST", "00000001", 1.0)


def test_strict_p50_does_not_accept_ties_at_median():
    windows = pd.DataFrame(
        {
            recurrence.FIRST: [1.0, 2.0, 2.0, 4.0],
            recurrence.SECOND: [4.0, 2.0, 2.0, 1.0],
        }
    )
    flagged, _ = recurrence.apply_strict_p50(windows)
    assert flagged["high_first"].tolist() == [False, False, False, True]
    assert flagged["high_second"].tolist() == [True, False, False, False]
    assert not flagged["high_both_same_window"].any()


def test_duplicate_windows_do_not_double_count_event_recurrence():
    flagged = pd.DataFrame(
        [
            {
                "event_id": "A",
                "window_lower_ft": 1.0,
                "window_upper_ft": 3.0,
                "high_first": True,
                "high_second": True,
            },
            {
                "event_id": "B",
                "window_lower_ft": 2.0,
                "window_upper_ft": 4.0,
                "high_first": True,
                "high_second": True,
            },
        ]
    )
    duplicated = pd.concat([flagged, flagged.iloc[[0]]], ignore_index=True)
    first = recurrence.recurrence_by_overlap(recurrence.event_regions(flagged))
    second = recurrence.recurrence_by_overlap(recurrence.event_regions(duplicated))
    pd.testing.assert_frame_equal(first, second)


@pytest.mark.parametrize(
    "events, intensities, expected_height",
    [([4, 4], [0.8, 0.8], 6.0), ([8, 4], [0.5, 1.0], 4.0)],
)
def test_v15_tie_breaks_are_preserved(events, intensities, expected_height):
    winner, considered = selector.select_v15_candidate(
        candidates([4.0, 6.0], events, intensities)
    )
    assert considered == 2
    assert winner["height_ft"] == expected_height


def test_reference_columns_cannot_change_v15_selection():
    original = candidates([4.0, 6.0, 8.0, 10.0], [10, 8, 6, 5], [0.99, 0.6, 0.9, 0.8])
    with_labels = original.assign(
        action_stage_ft=[-1000.0, 6.0, 1000.0, 8.0], signed_error_ft=[0.0] * 4
    )
    first, n1 = selector.select_v15_candidate(original)
    second, n2 = selector.select_v15_candidate(with_labels)
    pd.testing.assert_series_equal(first, second)
    assert n1 == n2 == 3


def test_empty_v15_candidates_remain_insufficient_evidence():
    winner, considered = selector.select_v15_candidate(pd.DataFrame())
    assert winner is None
    assert considered == 0
