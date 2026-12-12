"""Regression checks for the blind estimator."""

import json

import numpy as np
import pandas as pd
import pytest
from usgs_stage_peaks import process_stage_station

from usgs_action_stage_estimator import rising_limbs as rl


def sample():
    peaks = [2, 3, 4, 5, 6, 7, 8, 8]
    events = [[i, 0.0, p, True, 4] for i, p in enumerate(peaks)]
    links = []
    for i, p in enumerate(peaks):
        base = pd.Timestamp(year=2000 + i, month=1, day=1, tz="UTC")
        times = base + pd.to_timedelta([0, 10, 30, 45], unit="min")
        levels = [0, 0.5, p - 1, p]
        for j, t in enumerate(times):
            links.append([i, t, 4 * i + j, levels[j], i, False, True])
    return pd.DataFrame(events, columns=rl.EVENT), pd.DataFrame(links, columns=rl.LINK)


def test_uneven_times_and_ties():
    result, stats, d = rl.estimate_frames(*sample())
    assert list(stats.index) == [6, 7]
    assert list(stats.accel_count) == [2, 2]
    assert np.allclose(d.rate_ft_h[:3], [3, 19.5, 4])
    assert np.isclose(d.accel_ft_h2.iloc[1], 66)
    assert result["rise_rate"]["support"] == result["rise_rate"]["years"] == 2
    assert result["rise_rate"]["estimate_ft"] == 3.75
    assert result["joint"]["estimate_ft"] is None
    json.dumps(result, allow_nan=False)


def test_strict_boundary():
    e, links = sample()
    e = e.iloc[:1].assign(flow_start=3.73, flow_peak=4.73)
    result, stats, _ = rl.estimate_frames(e, links.iloc[:4])
    assert result["eligible"] == 0 and stats.empty
    assert result["joint"]["status"] == "none_retained"


def test_no_labels_or_gaps():
    e, links = sample()
    with pytest.raises(ValueError, match="columns"):
        rl.estimate_frames(e.assign(action_stage_ft=3), links)
    links.loc[25, "gap_before"] = True
    with pytest.raises(ValueError, match="Gap"):
        rl.estimate_frames(e, links)


def test_joint():
    e, links = sample()
    links.loc[[26, 30], "stage_ft"] = 1.75
    links.loc[[25, 29], "stage_ft"] = 0.25
    links.loc[[27, 31], "stage_ft"] = 2.5
    e["flow_peak"] = [2.0] * 6 + [2.5, 2.5]
    e.loc[:5, "rise_observed_usable"] = False
    assert rl.estimate_frames(e, links)[0]["retained"] == 0
    e.loc[:5, "rise_observed_usable"] = True
    result, _, _ = rl.estimate_frames(e, links)
    assert result["joint"]["support"] == 2
    assert result["joint"]["estimate_ft"] == 0.75


def test_detector_parquet(tmp_path):
    times = pd.date_range("2020-01-01", periods=40, freq="15min", tz="UTC")
    values = [x for p in [2, 3, 4, 5, 6, 7, 8, 8] for x in [0, 1, p, 0, 0]]
    obs = pd.DataFrame({"datetime": times, "Stage_ft": values})
    r = process_stage_station(obs, tmp_path, site_id="00123456")
    src = {
        "processing_package": "usgs-stage-peaks",
        "processing_version": "0.3.1",
        "site_id": r.site_id,
        "parameters": r.manifest["parameters"],
    }
    path = tmp_path / "source_provenance.json"
    path.write_text(json.dumps(src))
    first = rl.estimate_station(tmp_path)[0]
    assert first["site_id"] == "00123456" and first["retained"] == 2
    table = r.detected_events.assign(action_stage_ft=999.0)
    table.to_parquet(tmp_path / "detected_events.parquet", index=False)
    assert first == rl.estimate_station(tmp_path)[0]
    path.write_text(json.dumps({**src, "processing_version": "other"}))
    with pytest.raises(ValueError, match="detector"):
        rl.estimate_station(tmp_path)
