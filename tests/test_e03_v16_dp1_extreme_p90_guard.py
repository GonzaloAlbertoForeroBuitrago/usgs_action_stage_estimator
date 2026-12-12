"""Compatibility checks for the standalone research script, not a prediction path."""

import pandas as pd
from e03_v16_dp1_extreme_p90_guard import (
    Settings,
    calc_station,
    candidate_k,
    main,
    merged_intervals,
    overlapping_intervals,
    select_dp1,
    stage_segments,
)


def test_sample_size_is_heuristic_not_30_rule():
    s = Settings()
    assert candidate_k(0, s) == 0
    assert candidate_k(10, s) == 9
    assert candidate_k(200, s) == 36


def test_joint_overlap_merges_within_event_but_not_across_events():
    first = merged_intervals([(1, 2.5), (2.5, 3)])
    second = merged_intervals([(2, 2.6), (2.8, 3.1)])
    assert overlapping_intervals(first, second) == [(2, 2.6), (2.8, 3)]
    seg = stage_segments({"e1": [(1, 2.2), (1.3, 2.3)], "e2": [(1.5, 2)]}, 0.1)
    middle = seg.loc[(seg.stage_lower_ft >= 1.5) & (seg.stage_upper_ft <= 2)]
    assert (middle.joint_events == 2).all()


def test_dp1_checks_two_highest_not_global_most_recurrent():
    peaks = pd.DataFrame(
        {
            "stage_center_ft": [20, 15, 10],
            "joint_events": [3, 4, 40],
            "stage_lower_ft": [19, 14, 9],
            "stage_upper_ft": [21, 16, 11],
        }
    )
    assert select_dp1(peaks).stage_center_ft == 15
    assert select_dp1(peaks.iloc[:1]).stage_center_ft == 20


def make_case():
    events = pd.DataFrame(
        {
            "event_id": [f"E{i:02d}" for i in range(40)],
            "event_rise_ft": [6 if i < 9 else (4 if i < 21 else 2) for i in range(40)],
            "event_peak_stage_ft": [30 if i < 4 else 22 for i in range(40)],
        }
    )
    rows = []
    for i in range(40):
        eid = f"E{i:02d}"
        rows.append((eid, 17, 18, 0.1, 0.1))
        if i < 2:
            rows.append((eid, 24.5, 25.0, 10, 10))
        elif i < 4:
            rows.append((eid, 23.0, 23.5, 10, 10))
        elif i < 9:
            rows.append((eid, 18, 19, 10, 10))
    windows = pd.DataFrame(
        rows,
        columns=[
            "event_id",
            "window_lower_ft",
            "window_upper_ft",
            "first_score",
            "second_score",
        ],
    )
    return events, windows


def test_guard_replaces_only_weak_extreme_using_noaa_free_peak_p90():
    events, windows = make_case()
    info, eligible, concentrations = calc_station(events, windows, Settings())
    assert info["status"] == "completed"
    assert info["eligible_events"] == 40
    assert info["dp1_stage_ft"] == 24.75
    assert info["historical_peak_p90_ft"] < 24.5
    assert info["guarded_stage_ft"] == 18.5
    assert info["guard_changed_candidate"]
    assert info["guard_status"] == "replaced_weak_extreme"
    assert concentrations.joint_events.max() == 5


def test_few_events_and_all_low_score_are_reported_not_fabricated():
    events = pd.DataFrame(
        {
            "event_id": ["a", "b"],
            "event_rise_ft": [3.0, 1.2],
            "event_peak_stage_ft": [10.0, 11.0],
        }
    )
    windows = pd.DataFrame(
        {
            "event_id": ["a", "b"],
            "window_lower_ft": [7.0, 8.0],
            "window_upper_ft": [8.0, 9.0],
            "first_score": [1.0, 1.0],
            "second_score": [1.0, 1.0],
        }
    )
    result, _, _ = calc_station(events, windows, Settings())
    assert result["status"] == "no_joint_intervals"


def test_cli_keeps_noaa_out_of_selection(tmp_path):
    events, windows = make_case()
    events["state"] = windows["state"] = "TEST"
    events["site_id"] = windows["site_id"] = "00012345"
    ep = tmp_path / "events.csv"
    wp = tmp_path / "windows.csv"
    events.to_csv(ep, index=False)
    windows.to_csv(wp, index=False)
    stages = []
    for reference_stage in (19.0, 31.0):
        rpath = tmp_path / "reference.csv"
        pd.DataFrame(
            {
                "state": ["TEST"],
                "site_id": ["00012345"],
                "action_stage_ft": [reference_stage],
            }
        ).to_csv(rpath, index=False)
        out = tmp_path / f"out_{int(reference_stage)}"
        args = [
            "--events",
            str(ep),
            "--windows",
            str(wp),
            "--reference",
            str(rpath),
            "--output",
            str(out),
            "--strict",
        ]
        assert main(args) == 0
        candidates = pd.read_csv(out / "01_station_candidates_and_errors.csv")
        stages.append(float(candidates.loc[0, "guarded_stage_ft"]))
        assert (out / "05_signed_error_1ft_histogram.csv").exists()
        assert (out / "08_run_manifest.json").exists()
    assert stages == [18.5, 18.5]
