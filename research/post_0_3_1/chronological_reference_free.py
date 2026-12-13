"""Optional, reference-free post-0.3.1 rising-event stage research.

This is a *research* module, NOT the default published 0.3.1 estimator.
It only consumes original detector event fields, never reference thresholds,
previous estimates, reference labels, or errors. No machine learning.

The caller must separately verify original usgs-stage-peaks==0.3.1
source provenance, stage units/datum and event-row integrity. For the strict
national replay, the 2019-2022 rows were read using Parquet predicate filters
and SHA256-checked before this deterministic stage estimator was called.
"""
from __future__ import annotations

from decimal import Decimal

import numpy as np
import pandas as pd

from .hybrid_research_r1 import HybridSettings, cap_significant_events, significant_events
from .year_stability_r2c import analyze_years

INPUT_FIELDS = frozenset(
    {"event_row", "date_peak", "flow_start", "flow_peak", "rise_observed_usable"}
)
PROHIBITED_FIELDS = ("action_stage", "noaa", "reference", "prediction", "candidate")


def original_eligible_events(
    source_events: pd.DataFrame,
    *,
    from_utc: str = "2019-01-01T00:00:00Z",
    until_utc: str = "2023-01-01T00:00:00Z",
) -> pd.DataFrame:
    """Select only observed rises >1 ft inside a half-open UTC time period.

    Partitioning precedes any ranking, capping or stage calculation. The
    result excludes all non-input columns and records chronological UTC years.
    Unlike the published 0.3.1 OR_strict rule, this is the *post-0.3.1*
    experimental P80/cap4 population used for research, not a default change.
    """
    if not isinstance(source_events, pd.DataFrame):
        raise TypeError("source_events must be a pandas DataFrame")
    absent = INPUT_FIELDS.difference(source_events.columns)
    if absent:
        raise ValueError(f"Missing source event fields: {sorted(absent)}")
    unsafe = [
        name for name in source_events.columns
        if any(token in str(name).lower() for token in PROHIBITED_FIELDS)
    ]
    if unsafe:
        raise ValueError(f"Reference or prior-prediction fields are prohibited: {unsafe}")
    start, stop = pd.Timestamp(from_utc), pd.Timestamp(until_utc)
    if start.tzinfo is None or stop.tzinfo is None:
        raise ValueError("UTC-aware period boundaries are required")
    start = start.tz_convert("UTC")
    stop = stop.tz_convert("UTC")
    if start >= stop:
        raise ValueError("Chronological period has no duration")
    # Keep only original detector fields. Ranking is applied *after* filtering.
    d = source_events.loc[:, sorted(INPUT_FIELDS)]
    t = pd.to_datetime(d.date_peak, format="mixed", utc=True, errors="raise")
    if t.isna().any():
        raise ValueError("Missing original peak timestamps")
    mask = (t >= start) & (t < stop)
    d = d.loc[mask].copy()
    t = t.loc[mask]
    if d.event_row.isna().any() or d.event_row.duplicated().any():
        raise ValueError("Event identifier is missing or repeated in the selected period")
    if d.empty:
        return pd.DataFrame(columns=["event_row", "start_ft", "peak_ft", "year"])
    a = d.flow_start.to_numpy(float)
    b = d.flow_peak.to_numpy(float)
    usable = d.rise_observed_usable.fillna(False).astype(bool).to_numpy()
    rise = b - a
    finite = np.isfinite(a) & np.isfinite(b)
    good = usable & finite & (rise > 1.0)
    # Preserve exact-1-ft decimal boundary behavior of the audited event runner.
    for k in np.flatnonzero(usable & finite & (np.abs(rise - 1.0) <= 1e-10)):
        good[k] = Decimal(str(float(b[k]))) - Decimal(str(float(a[k]))) > Decimal("1")
    return pd.DataFrame(
        {
            "event_row": d.event_row.to_numpy()[good],
            "start_ft": a[good],
            "peak_ft": b[good],
            "year": t.dt.year.to_numpy(int)[good],
        }
    ).reset_index(drop=True)


def estimate_h0_chronological(
    eligible: pd.DataFrame, *, cfg: HybridSettings = HybridSettings()
) -> dict:
    """Recompute experimental capped P80 H0 and descriptive temporal grade.

    No user-supplied stage targets, historical winning heights, reference
    columns or fitted models. H0 uses selected event midpoints in gage feet.
    The A/B/C/D grade measures internal year stability, NOT probability of
    predicting Action Stage, nor confirmation of physical bankfull.
    """
    required = {"event_row", "start_ft", "peak_ft", "year"}
    if required.difference(eligible.columns):
        raise ValueError(f"Missing eligible event fields: {sorted(required.difference(eligible.columns))}")
    prohibited = [
        key for key in eligible.columns
        if any(token in str(key).lower() for token in PROHIBITED_FIELDS)
    ]
    if prohibited:
        raise ValueError("Action Stage/reference/prior predictions are not allowed")
    if eligible.event_row.isna().any() or eligible.event_row.duplicated().any():
        raise ValueError("Missing or duplicate eligible event row IDs")
    if eligible.year.isna().any():
        raise ValueError("Missing source-event years")
    if len(eligible) < 2:
        return {
            "estimate_ft": None, "grade": "D", "status": "no_estimate",
            "reason": "too_few_eligible_events", "eligible": len(eligible),
            "p80_events": 0, "capped_events": 0, "years": 0,
            "half_shift_ft": None, "loyo_max_shift_ft": None, "peak_spread_ft": None,
        }
    p80 = significant_events(eligible, cfg)
    capped = cap_significant_events(p80, cfg)
    if len(capped) < 2:
        estimate = None
    else:
        estimate = float(((capped.start_ft + capped.peak_ft) / 2).mean())
    # Original R2-C temporal-grade function is archived unchanged beside this
    # wrapper. It expects the independently selected event table and H0.
    if estimate is not None:
        variants, diagnostic = analyze_years(
            capped,
            estimate,
            None,
            lambda d: (
                float(((d.start_ft + d.peak_ft) / 2).mean()) if len(d) >= 2 else None,
                None,
            ),
        )
        if variants["H0_recomputed"] != estimate:
            raise AssertionError("Historical midpoint changed after grade analysis")
    else:
        diagnostic = {"grade": "D", "years": 0, "half_difference_ft": None,
                      "loyo_max_shift_ft": None, "peak_spread_ft": None}
    return {
        "estimate_ft": estimate,
        "grade": diagnostic["grade"],
        "status": "candidate" if estimate is not None else "no_estimate",
        "reason": "selected_period" if estimate is not None else "too_few_capped_events",
        "eligible": int(len(eligible)),
        "p80_events": int(len(p80)),
        "capped_events": int(len(capped)),
        "years": int(diagnostic["years"]),
        "half_shift_ft": diagnostic["half_difference_ft"],
        "loyo_max_shift_ft": diagnostic["loyo_max_shift_ft"],
        "peak_spread_ft": diagnostic["peak_spread_ft"],
    }


def estimate_from_original_events(
    source_events: pd.DataFrame,
    *,
    from_utc: str = "2019-01-01T00:00:00Z",
    until_utc: str = "2023-01-01T00:00:00Z",
) -> dict:
    """Deterministic opt-in chronology experiment on verified source rows."""
    eligible = original_eligible_events(
        source_events, from_utc=from_utc, until_utc=until_utc
    )
    return estimate_h0_chronological(eligible)
