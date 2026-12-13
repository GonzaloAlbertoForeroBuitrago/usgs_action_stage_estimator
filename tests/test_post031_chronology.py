"""Portable post-0.3.1 research tests: no Action Stage or ML."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from research.post_0_3_1.chronological_reference_free import (
    estimate_from_original_events,
    estimate_h0_chronological,
    original_eligible_events,
)
from research.post_0_3_1.hybrid_research_r1 import (
    cap_significant_events,
    significant_events,
)


def source(years=range(2019, 2023), per_year=16):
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


def test_identical_to_original_significance_and_cap():
    e = original_eligible_events(source())
    p80 = significant_events(e)
    capped = cap_significant_events(p80)
    x = estimate_h0_chronological(e)
    assert x["p80_events"] == len(p80)
    assert x["capped_events"] == len(capped)
    assert len(capped) <= 4 * capped.year.nunique()
    assert x["estimate_ft"] == pytest.approx(
        float(((capped.start_ft + capped.peak_ft) / 2).mean())
    )


def test_future_event_stage_mutation_has_zero_influence():
    d = source(range(2019, 2027))
    first = estimate_from_original_events(d)
    changed = d.copy()
    changed.loc[changed.date_peak.str[:4].astype(int) >= 2023, "flow_peak"] += 1000000
    assert estimate_from_original_events(changed) == first


def test_future_event_additions_have_zero_influence():
    before = estimate_from_original_events(source())
    after = estimate_from_original_events(
        pd.concat([source(), source(range(2023, 2027))])
    )
    assert after == before


def test_grade_is_internal_not_reference_based():
    x = estimate_from_original_events(source())
    assert x["grade"] in "ABCD" and x["status"] == "candidate"
    assert "action_stage" not in x and "reference" not in x


def test_prohibited_reference_column_fails_closed():
    with pytest.raises(ValueError, match="prohibited"):
        estimate_from_original_events(source().assign(Action_Stage_ft=7))
    with pytest.raises(ValueError, match="not allowed"):
        estimate_h0_chronological(
            original_eligible_events(source()).assign(previous_candidate_ft=4)
        )


def test_one_event_abstains():
    x = estimate_from_original_events(source(per_year=1).iloc[:1])
    assert x["grade"] == "D" and x["estimate_ft"] is None


def test_empty_period_abstains():
    x = estimate_from_original_events(source(range(2024, 2025)))
    assert x["grade"] == "D" and x["estimate_ft"] is None


def test_one_ft_exact_excluded_but_strictly_greater_retained():
    x = source(per_year=3).iloc[:3].copy()
    x.loc[x.index[0], ["flow_start", "flow_peak"]] = [2, 3]
    x.loc[x.index[1], ["flow_start", "flow_peak"]] = [2, 3.0000000001]
    x.loc[x.index[2], "rise_observed_usable"] = False
    e = original_eligible_events(x)
    assert len(e) == 1 and e.iloc[0].event_row == x.iloc[1].event_row


def test_one_ft_floating_point_roundoff_corrected():
    x = source(per_year=1).iloc[:1].copy()
    x.loc[x.index[0], ["flow_start", "flow_peak"]] = [0.1, 1.1]
    assert original_eligible_events(x).empty


def test_utc_date_crosses_year_boundary():
    x = source(per_year=1).iloc[:1].copy()
    x.loc[x.index[0], "date_peak"] = "2023-01-01T01:00:00+02:00"
    out = original_eligible_events(x)
    assert len(out) == 1 and out.iloc[0].year == 2022


def test_end_boundary_exclusive():
    x = source(per_year=1).iloc[:1].copy()
    x.loc[x.index[0], "date_peak"] = "2023-01-01T00:00:00Z"
    assert original_eligible_events(x).empty


def test_missing_source_fields_fails():
    with pytest.raises(ValueError, match="Missing"):
        original_eligible_events(source().drop(columns=["flow_start"]))


def test_duplicate_ids_fails():
    x = source(per_year=2).iloc[:2].copy()
    x.iloc[1, x.columns.get_loc("event_row")] = x.iloc[0].event_row
    with pytest.raises(ValueError, match="repeated"):
        original_eligible_events(x)


def test_invalid_period_fails():
    with pytest.raises(ValueError, match="duration"):
        original_eligible_events(
            source(), from_utc="2022-01-01T00:00:00Z", until_utc="2020-01-01T00:00:00Z"
        )


def test_order_invariance():
    x = source()
    assert estimate_from_original_events(x) == estimate_from_original_events(
        x.sample(frac=1, random_state=78)
    )


def test_future_reference_column_rejected_even_if_only_future_rows():
    x = source(range(2019, 2024)).assign(reference_stage=17.0)
    with pytest.raises(ValueError):
        estimate_from_original_events(x)


def test_nonfinite_usable_rejected_by_filter():
    x = source(per_year=2).iloc[:2].copy()
    x.loc[x.index[0], "flow_peak"] = np.nan
    assert len(original_eligible_events(x)) == 1


@pytest.mark.parametrize(
    ("n_years", "midpoint", "grade", "n_p80", "n_cap"),
    [(3, 3.1365, "B", 10, 10), (4, 3.1453846153846152, "B", 13, 13)],
)
def test_expected_original_chronological_results(
    n_years, midpoint, grade, n_p80, n_cap
):
    """Golden parity fixtures from the independently tested R1 chronology."""
    data = original_eligible_events(source(range(2019, 2019 + n_years)))
    result = estimate_h0_chronological(data)
    assert result["estimate_ft"] == pytest.approx(midpoint, abs=1e-12)
    assert result["grade"] == grade
    assert result["p80_events"] == n_p80
    assert result["capped_events"] == n_cap
