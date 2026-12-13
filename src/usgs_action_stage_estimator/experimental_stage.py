"""Experimental post-0.3.1 stage midpoint and year-stability grade.

This opt-in API consumes verified original usgs-stage-peaks 0.3.1 event rows.
It does not read Action Stage, NOAA references, previous estimates or errors,
and does not perform peak detection, stage derivative estimation or ML.
It is a stage-based research comparator, NOT verified bankfull or flood guidance.

Source provenance and local datum must be verified by the caller *before*
passing a DataFrame. This module never changes the public rising_limbs API.
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pandas as pd

METHOD_VERSION = "POST031-H0-P80-CAP4-CHRONO-R1"
_SOURCE_COLUMNS = (
    "event_row",
    "date_peak",
    "flow_start",
    "flow_peak",
    "rise_observed_usable",
)
_PROHIBITED = (
    "action_stage",
    "noaa",
    "reference",
    "nws",
    "prediction",
    "candidate",
    "previous_stage",
    "signed_error",
)


def _safe_columns(frame: pd.DataFrame, required: set[str]) -> None:
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("Source must be a pandas DataFrame")
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing original source columns: {sorted(missing)}")
    unsafe = [
        name
        for name in frame.columns
        if any(token in str(name).lower() for token in _PROHIBITED)
    ]
    if unsafe:
        raise ValueError(f"Action Stage or previous estimates prohibited: {unsafe}")


def _eligible(
    events: pd.DataFrame, *, from_utc: str, until_utc: str
) -> pd.DataFrame:
    """Filter years before calculating any station percentile or event cap."""
    _safe_columns(events, set(_SOURCE_COLUMNS))
    start = pd.Timestamp(from_utc)
    stop = pd.Timestamp(until_utc)
    if start.tzinfo is None or stop.tzinfo is None:
        raise ValueError("UTC-aware time boundaries required")
    start = start.tz_convert("UTC")
    stop = stop.tz_convert("UTC")
    if start >= stop:
        raise ValueError("Historical period must have positive duration")
    original = events.loc[:, list(_SOURCE_COLUMNS)]
    timestamps = pd.to_datetime(
        original["date_peak"], format="mixed", utc=True, errors="raise"
    )
    if timestamps.isna().any():
        raise ValueError("Missing event peak timestamps")
    inside = (timestamps >= start) & (timestamps < stop)
    selected = original.loc[inside].copy()
    years = timestamps.loc[inside].dt.year.to_numpy(int)
    if selected.event_row.isna().any() or selected.event_row.duplicated().any():
        raise ValueError("Missing or repeated selected event ID")
    if selected.empty:
        return pd.DataFrame(
            columns=["event_row", "start_ft", "peak_ft", "year"]
        )
    h0 = selected.flow_start.to_numpy(float)
    h1 = selected.flow_peak.to_numpy(float)
    usable = selected.rise_observed_usable.fillna(False).astype(bool).to_numpy()
    finite = np.isfinite(h0) & np.isfinite(h1)
    rise = h1 - h0
    good = usable & finite & (rise > 1.0)
    borderline = np.flatnonzero(usable & finite & (np.abs(rise - 1) <= 1e-10))
    for k in borderline:
        good[k] = (
            Decimal(str(float(h1[k]))) - Decimal(str(float(h0[k])))
            > Decimal("1")
        )
    return pd.DataFrame(
        {
            "event_row": selected.event_row.to_numpy()[good],
            "start_ft": h0[good],
            "peak_ft": h1[good],
            "year": years[good],
        }
    ).reset_index(drop=True)


def _p80_cap4(eligible: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Recompute P80 of geometric percentile ranks, followed by pooled cap4."""
    if eligible.empty:
        return eligible.copy(), 0
    events = eligible.copy()
    events["rise_ft"] = events.peak_ft - events.start_ft
    peak_rank = events.peak_ft.rank(pct=True, method="average")
    rise_rank = events.rise_ft.round(10).rank(pct=True, method="average")
    score = np.sqrt(peak_rank * rise_rank)
    cutoff = float(np.quantile(score, 0.80))
    subset = events.loc[score >= cutoff].copy()
    n_p80 = len(subset)
    if subset.empty:
        return subset, 0
    peak_rank = subset.peak_ft.rank(pct=True, method="average")
    rise_rank = subset.rise_ft.round(10).rank(pct=True, method="average")
    subset["cap_rank"] = peak_rank * rise_rank
    budget = 4 * subset.year.nunique()
    capped = subset.sort_values(
        ["cap_rank", "peak_ft", "rise_ft", "event_row"],
        ascending=[False, False, False, True],
        kind="stable",
    ).head(budget)
    return (
        capped.sort_values("event_row", kind="stable").reset_index(drop=True),
        n_p80,
    )


def _year_grade(capped: pd.DataFrame, stage: float) -> dict:
    """R2-C year grade; a descriptive stability class, not a probability."""
    years = capped.year.to_numpy(dtype=int)
    unique = np.unique(years)
    count = len(unique)
    centers = (capped.start_ft.to_numpy(float) + capped.peak_ft.to_numpy(float)) / 2
    spread = float(capped.peak_ft.max() - capped.peak_ft.min())
    half_shift = None
    loo_shift = None
    if count >= 2:
        mid = count // 2
        early = centers[np.isin(years, unique[:mid])]
        late = centers[np.isin(years, unique[mid:])]
        half_shift = abs(float(early.mean()) - float(late.mean()))
    if count >= 3:
        deviations = [
            abs(float(centers[years != y].mean()) - stage)
            for y in unique
            if int(np.count_nonzero(years != y)) >= 2
        ]
        loo_shift = max(deviations) if deviations else None
    strong = (
        count >= 4
        and spread >= 2.0
        and half_shift is not None
        and half_shift <= 1.0
        and loo_shift is not None
        and loo_shift <= 1.0
    )
    moderate = (
        count >= 3
        and half_shift is not None
        and half_shift <= 2.0
        and loo_shift is not None
        and loo_shift <= 2.0
    )
    return {
        "grade": "A" if strong else "B" if moderate else "C",
        "years": count,
        "half_shift_ft": half_shift,
        "loyo_max_shift_ft": loo_shift,
        "peak_spread_ft": spread,
    }


def estimate_experimental_stage(
    original_events: pd.DataFrame, *, from_utc: str, until_utc: str
) -> dict:
    """Calculate a blind experimental H0 height from a specific UTC period.

    Pass the validated original detector event records, with columns
    event_row/date_peak/flow_start/flow_peak/rise_observed_usable.
    The date range is required so that future rows cannot affect percentile
    ranks or the event cap. Stage estimates remain in the input's gage datum.
    Do not interpret the A/B/C/D grade as a flood-warning confidence score.
    """
    eligible = _eligible(original_events, from_utc=from_utc, until_utc=until_utc)
    empty = {
        "method": METHOD_VERSION,
        "estimate_ft": None,
        "grade": "D",
        "status": "no_estimate",
        "reason": "too_few_eligible_events",
        "eligible": int(len(eligible)),
        "p80_events": 0,
        "capped_events": 0,
        "years": 0,
        "half_shift_ft": None,
        "loyo_max_shift_ft": None,
        "peak_spread_ft": None,
    }
    if len(eligible) < 2:
        return empty
    capped, n_p80 = _p80_cap4(eligible)
    empty["p80_events"] = int(n_p80)
    empty["capped_events"] = int(len(capped))
    if len(capped) < 2:
        empty["reason"] = "too_few_capped_events"
        return empty
    stage = float(((capped.start_ft + capped.peak_ft) / 2).mean())
    temporal = _year_grade(capped, stage)
    return {
        "method": METHOD_VERSION,
        "estimate_ft": stage,
        "status": "candidate",
        "reason": "selected_period",
        "eligible": int(len(eligible)),
        "p80_events": int(n_p80),
        "capped_events": int(len(capped)),
        **temporal,
    }
