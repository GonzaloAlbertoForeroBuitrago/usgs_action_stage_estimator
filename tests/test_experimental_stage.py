"""Regression checks for opt-in 0.3.2 development-stage inference."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from research.post_0_3_1.chronological_reference_free import (
    estimate_from_original_events,
)
from usgs_action_stage_estimator import rising_limbs
from usgs_action_stage_estimator.experimental_stage import (
    METHOD_VERSION,
    estimate_experimental_stage,
)


def _events(years=range(2019, 2023), per_year=16):
    rows = []
    for year in years:
        for j in range(per_year):
            rows.append(
                {
                    "event_row": (year - 2019) * per_year + j,
                    "date_peak": f"{year}-04-01T00:00:00+00:00",
                    "flow_start": 1.0 + (j % 5) * 0.2,
                    "flow_peak": 3.0 + (j % 7) * 0.35 + (year - 2019) * 0.03,
                    "rise_observed_usable": True,
                }
            )
    return pd.DataFrame(rows)


def _estimate(events):
    return estimate_experimental_stage(
        events,
        from_utc="2019-01-01T00:00:00Z",
        until_utc="2023-01-01T00:00:00Z",
    )


@pytest.mark.parametrize("count", [2, 3, 4])
def test_research_source_parity(count):
    rows = _events(range(2019, 2019 + count))
    source = estimate_from_original_events(rows)
    candidate = _estimate(rows)
    assert candidate["method"] == METHOD_VERSION
    for key in (
        "estimate_ft",
        "grade",
        "status",
        "reason",
        "eligible",
        "p80_events",
        "capped_events",
        "years",
        "half_shift_ft",
        "loyo_max_shift_ft",
        "peak_spread_ft",
    ):
        if isinstance(source[key], float):
            assert candidate[key] == pytest.approx(source[key], abs=1e-12)
        else:
            assert candidate[key] == source[key]
    json.dumps(candidate, allow_nan=False)


def test_future_observation_mutation_does_not_influence_past():
    all_rows = _events(range(2019, 2027))
    first = _estimate(all_rows)
    changed = all_rows.copy()
    future = changed.date_peak.str[:4].astype(int) >= 2023
    changed.loc[future, "flow_peak"] += 10000
    assert _estimate(changed) == first
    assert _estimate(_events(range(2019, 2023))) == first


@pytest.mark.parametrize(
    "name", ["Action_Stage_ft", "reference_stage", "prior_candidate_ft"]
)
def test_reference_information_fails_closed(name):
    with pytest.raises(ValueError, match="prohibited"):
        _estimate(_events().assign(**{name: 8.0}))


def test_missing_fields_rejected():
    with pytest.raises(ValueError, match="Missing"):
        _estimate(_events().drop(columns=["flow_start"]))


def test_no_eligible_rises_abstains():
    rows = _events(range(2024, 2025))
    result = _estimate(rows)
    assert result["estimate_ft"] is None
    assert result["grade"] == "D"


def test_one_ft_decimal_boundary():
    rows = _events(per_year=3).iloc[:3].copy()
    rows.loc[rows.index[0], ["flow_start", "flow_peak"]] = [0.1, 1.1]
    rows.loc[rows.index[1], ["flow_start", "flow_peak"]] = [2.0, 3.0000000001]
    rows.loc[rows.index[2], "rise_observed_usable"] = False
    result = _estimate(rows)
    assert result["eligible"] == 1
    assert result["estimate_ft"] is None


def test_utc_boundary_and_input_order():
    rows = _events()
    first = _estimate(rows)
    assert first == _estimate(rows.sample(frac=1, random_state=17))
    rows = rows.iloc[:2].copy()
    rows.loc[rows.index[0], "date_peak"] = "2023-01-01T01:00:00+02:00"
    rows.loc[rows.index[1], "date_peak"] = "2023-01-01T00:00:00Z"
    assert _estimate(rows)["eligible"] == 1


def test_public_031_interfaces_still_exist():
    assert callable(rising_limbs.estimate_station)
    assert callable(rising_limbs.estimate_frames)
    import usgs_action_stage_estimator

    assert not hasattr(usgs_action_stage_estimator, "estimate_experimental_stage")


def test_invalid_period_rejected():
    with pytest.raises(ValueError, match="positive"):
        estimate_experimental_stage(
            _events(),
            from_utc="2024-01-01T00:00:00Z",
            until_utc="2023-01-01T00:00:00Z",
        )
    with pytest.raises(ValueError, match="UTC-aware"):
        estimate_experimental_stage(
            _events(),
            from_utc="2019-01-01",
            until_utc="2023-01-01",
        )


def test_nan_and_incomplete_rises_do_not_contribute():
    rows = _events()
    rows.loc[rows.index[0], "flow_peak"] = np.nan
    rows.loc[rows.index[1], "rise_observed_usable"] = False
    result = _estimate(rows)
    assert result["eligible"] == len(rows) - 2
