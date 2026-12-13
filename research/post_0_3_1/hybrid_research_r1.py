"""Optional research-only fusion of stage moments and derivative evidence.

This module does not import NOAA/NWPS references, legacy predictions or crossing
labels. It requires input moments and derivative profiles traceable to
usgs-stage-peaks==0.3.1. Existing published estimators remain unchanged.

This is a research strategy, not an operational bankfull-stage detector.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class HybridSettings:
    percentile: float = 0.80
    events_per_year: int = 4
    stage_step_ft: float = 0.25
    stage_window_ft: float = 1.0
    search_radius_ft: float = 2.0
    transition_radius_ft: float = 1.0
    min_joint_events: int = 2
    min_joint_years: int = 2
    min_transition_events: int = 3
    min_transition_years: int = 2
    min_crest_spread_ft: float = 2.0

    def __post_init__(self):
        if not (0 < self.percentile < 1):
            raise ValueError("Percentile must be between zero and one")
        if self.events_per_year < 1 or self.min_joint_events < 2:
            raise ValueError("Invalid recurrence support settings")
        if self.min_joint_years < 1 or self.min_transition_years < 2:
            raise ValueError("Invalid year support settings")
        if min(self.stage_step_ft, self.stage_window_ft, self.search_radius_ft) <= 0:
            raise ValueError("Stage widths and search radius must be positive")
        if self.transition_radius_ft <= 0 or self.min_crest_spread_ft < 0:
            raise ValueError("Invalid transition settings")


def _rank(values: pd.Series) -> pd.Series:
    return values.rank(pct=True, method="average")


def significant_events(
    events: pd.DataFrame, cfg: HybridSettings = HybridSettings()
) -> pd.DataFrame:
    """Recompute the top-percentile event subset using only stage endpoints.

    This function never consumes saved ``Q80`` selection flags. All eligible
    events (strictly >1-ft rising limbs) must be supplied.
    """
    required = {"event_row", "start_ft", "peak_ft"}
    if not required.issubset(events.columns):
        raise ValueError(f"Missing columns: {sorted(required - set(events.columns))}")
    if events.event_row.isna().any() or events.event_row.duplicated().any():
        raise ValueError("Event keys must be unique")
    e = events.copy()
    e["rise_ft"] = e.peak_ft - e.start_ft
    valid = np.isfinite(e[["start_ft", "peak_ft", "rise_ft"]].to_numpy()).all(axis=1)
    if not valid.all():
        raise ValueError("Expect finite rises")
    strictly_positive = e.rise_ft.to_numpy(float) > 1.0
    uncertain = np.flatnonzero(np.abs(e.rise_ft.to_numpy(float) - 1.0) <= 1e-10)
    for i in uncertain:
        strictly_positive[i] = (
            Decimal(str(float(e.peak_ft.iloc[i])))
            - Decimal(str(float(e.start_ft.iloc[i])))
            > Decimal("1")
        )
    if not strictly_positive.all():
        raise ValueError("Expect valid >1-ft rises only")
    if e.empty:
        return e
    e["rank_peak"] = _rank(e.peak_ft)
    e["rank_rise"] = _rank(e.rise_ft.round(10))
    e["size_score"] = np.sqrt(e.rank_peak * e.rank_rise)
    cut = float(np.quantile(e.size_score, cfg.percentile))
    return e[e.size_score >= cut].copy()


def cap_significant_events(
    group: pd.DataFrame, cfg: HybridSettings = HybridSettings()
) -> pd.DataFrame:
    """Apply a pooled event budget without using Action Stage or prior heights."""
    required = {"event_row", "start_ft", "peak_ft", "year"}
    if not required.issubset(group.columns):
        raise ValueError(f"Missing columns: {sorted(required - set(group.columns))}")
    if group.year.isna().any():
        raise ValueError("Year missing from significant event")
    if group.empty:
        return group.copy()
    e = group.copy()
    e["rise_ft"] = e.peak_ft - e.start_ft
    e["cap_rank"] = _rank(e.peak_ft) * _rank(e.rise_ft.round(10))
    limit = cfg.events_per_year * e.year.nunique()
    e = e.sort_values(
        ["cap_rank", "peak_ft", "rise_ft", "event_row"],
        ascending=[False, False, False, True],
        kind="stable",
    ).head(limit)
    return e.sort_values("event_row", kind="stable").reset_index(drop=True)


def capped_events(
    events: pd.DataFrame, cfg: HybridSettings = HybridSettings()
) -> pd.DataFrame:
    """Select and cap the 0.3.1 rising events from an unfiltered event table."""
    return cap_significant_events(significant_events(events, cfg), cfg)


def moment_anchor(events: pd.DataFrame) -> tuple[float | None, float | None]:
    """Compute midpoint control and moment-based stage independently.

    Adjusted skewness changes the event center by at most half its stage SD.
    Derivative rank weights remain bounded between 0.5 and 1.0.
    """
    if len(events) < 2:
        return None, None
    midpoint = float(((events.start_ft + events.peak_ft) / 2).mean())
    fields = {
        "stage_mean",
        "stage_sample_variance",
        "stage_adjusted_skew",
        "rate_n",
        "acceleration_n",
        "rate_mean",
        "acceleration_sample_variance",
    }
    if not fields.issubset(events.columns):
        raise ValueError(f"Missing moment columns: {sorted(fields - set(events.columns))}")
    good = (
        (events.rate_n >= 2)
        & (events.acceleration_n >= 2)
        & (events.rate_mean > 0)
        & (events.acceleration_sample_variance > 0)
        & (events.stage_sample_variance > 0)
        & np.isfinite(events.stage_mean)
    )
    d = events[good]
    if len(d) < 2:
        return midpoint, None
    shape = d.stage_adjusted_skew.fillna(0).clip(-1, 1) * np.sqrt(d.stage_sample_variance) / 2
    center = (d.stage_mean + shape).clip(lower=d.start_ft + 0.5, upper=d.peak_ft - 0.5)
    weights = 0.5 + 0.5 * np.sqrt(_rank(d.rate_mean) * _rank(d.acceleration_sample_variance))
    value = float(np.average(center, weights=weights))
    if not np.isfinite(value):
        raise ValueError("Nonfinite moment stage")
    return midpoint, value


def derivative_evidence(
    profile: pd.DataFrame,
    origin_ft: float,
    anchor_ft: float,
    cfg: HybridSettings = HybridSettings(),
) -> dict:
    """Evaluate a continuous stage using independently calculated stage windows.

    A genuine positive derivative vote requires both signals in the same event
    within a fully traversed window. The 1-ft profiles already count one vote
    per event per grid window; this function never imports earlier candidates.
    """
    required = {"grid", "joint_events", "joint_years", "exposed", "shape_score"}
    if not required.issubset(profile.columns):
        raise ValueError(f"Missing profile columns: {sorted(required - set(profile.columns))}")
    if profile.grid.duplicated().any():
        raise ValueError("Duplicate stage-window grids")
    p = profile.copy()
    if len(p) == 0:
        return dict(stage_ft=anchor_ft, grade="C", support=0, years=0, moved=False)
    if (p.joint_events > p.exposed).any() or (p.joint_years > p.joint_events).any():
        raise ValueError("Impossible event/column support")
    centers = origin_ft + p.grid.to_numpy(float) * cfg.stage_step_ft
    valid = (p.joint_events >= cfg.min_joint_events) & (p.joint_years >= cfg.min_joint_years)
    near = valid & (np.abs(centers - anchor_ft) <= cfg.search_radius_ft + 1e-10)
    # H2: confirmation of the continuous stage; window center need not equal it.
    inside = valid & (np.abs(centers - anchor_ft) <= cfg.stage_window_ft / 2 + 1e-10)
    h2 = dict(
        stage_ft=anchor_ft,
        grade="B" if inside.any() else "C",
        support=int(p.joint_events[inside].max()) if inside.any() else 0,
        years=int(p.joint_years[inside].max()) if inside.any() else 0,
        moved=False,
    )
    if inside.any():
        # Preserve a continuous statistical height whenever that height itself
        # already has multi-year, multi-event joint derivative support.
        return {"H2": h2, "H3": h2.copy()}
    if not near.any():
        return {"H2": h2, "H3": h2.copy()}
    indices = np.flatnonzero(near.to_numpy())
    distances = centers[indices] - anchor_ft
    strength = p.shape_score.to_numpy(float)[indices]
    if not np.isfinite(strength).all() or (strength < 0).any():
        raise ValueError("Invalid joint derivative weights")
    priority = strength / (1 + distances**2)
    choice = indices[
        np.lexsort(
            (
                centers[indices],
                p.joint_events.to_numpy()[indices],
                p.joint_years.to_numpy()[indices],
                priority,
            )
        )[-1]
    ]
    h3 = dict(
        stage_ft=float(centers[choice]),
        grade="B",
        support=int(p.joint_events.iloc[choice]),
        years=int(p.joint_years.iloc[choice]),
        moved=bool(abs(float(centers[choice]) - anchor_ft) > 1e-10),
    )
    return {"H2": h2, "H3": h3}


def physical_transition(
    turns: pd.DataFrame,
    anchor_ft: float,
    cfg: HybridSettings = HybridSettings(),
) -> dict:
    """Look for both slowdown types near a proposed stage, without labels.

    This is a *confidence screen*, not proof of bankfull. In each event only its
    strongest transition contributes. No Action Stage or previously selected
    winning transition appears in the inputs.
    """
    needed = {"event", "year", "peak_ft", "kind", "level_ft", "strength"}
    if not needed.issubset(turns.columns):
        raise ValueError(f"Missing transition columns: {sorted(needed - set(turns.columns))}")
    local = turns[
        turns.kind.isin(["A", "B"])
        & (turns.level_ft - anchor_ft).abs().le(cfg.transition_radius_ft)
    ].copy()
    if local.empty:
        return dict(confirmed=False, stage_ft=None, events=0, years=0)
    local = local.sort_values(
        ["strength", "event"], ascending=[False, True], kind="stable"
    ).drop_duplicates("event")
    n = len(local)
    years = int(local.year.nunique())
    crest_spread = float(local.peak_ft.max() - local.peak_ft.min())
    enough = (
        n >= cfg.min_transition_events
        and years >= cfg.min_transition_years
        and crest_spread >= cfg.min_crest_spread_ft
        and set(local.kind) == {"A", "B"}
    )
    if not enough:
        return dict(confirmed=False, stage_ft=None, events=n, years=years)
    # Weighted median is robust to the outlying strongest transition.
    samples = local.sort_values(["level_ft", "event"], kind="stable")
    w = samples.strength.to_numpy(float)
    if not np.isfinite(w).all() or (w < 0).any():
        raise ValueError("Invalid transition strengths")
    if w.sum() <= 0:
        return dict(confirmed=False, stage_ft=None, events=n, years=years)
    k = int(np.searchsorted(np.cumsum(w), w.sum() / 2, side="left"))
    center = float(samples.level_ft.iloc[k])
    return dict(
        confirmed=True,
        stage_ft=center,
        events=n,
        years=years,
        crest_spread_ft=crest_spread,
    )


def estimate_selected_events(
    selected: pd.DataFrame,
    profile: pd.DataFrame,
    origin_ft: float,
    turns: pd.DataFrame | None = None,
    cfg: HybridSettings = HybridSettings(),
) -> list[dict]:
    """H0 midpoint; H1 moment; H2 confirmation; H3 refinement; H4 physics.

    No reference argument exists by design. H4 does not lower the grade of H3
    when the physical signature is absent; that absence is explicitly recorded.
    """
    midpoint, moment = moment_anchor(selected)
    anchor = moment if moment is not None else midpoint
    base = dict(events=len(selected), control_midpoint_ft=midpoint, moment_anchor_ft=moment)
    out = []
    for method, value in (("H0_midpoint", midpoint), ("H1_moment", moment)):
        out.append(
            dict(
                method=method,
                estimate_ft=value,
                status="candidate" if value is not None else "insufficient_moments",
                grade="C" if value is not None else "D",
                **base,
            )
        )
    if anchor is None:
        for method in ("H2_confirmed_center", "H3_joint_refined", "H4_transition_confirmed", "H4_shift_sensitivity"):
            out.append(dict(method=method, estimate_ft=None, status="no_anchor", grade="D", **base))
        return out
    evidence = derivative_evidence(profile, origin_ft, anchor, cfg)
    for name, label in (("H2", "H2_confirmed_center"), ("H3", "H3_joint_refined")):
        e = evidence[name]
        out.append(
            dict(
                method=label,
                estimate_ft=e["stage_ft"],
                status="candidate",
                grade=e["grade"],
                joint_events=e["support"],
                joint_years=e["years"],
                moved=e["moved"],
                **base,
            )
        )
    # H4's primary output is confidence-only. A recurring physical slowdown
    # cannot yet be called bankfull: the national null tests were unfavorable.
    h3 = evidence["H3"]
    empty_turns = pd.DataFrame(
        columns=["event", "year", "peak_ft", "kind", "level_ft", "strength"]
    )
    transition = physical_transition(
        turns if turns is not None else empty_turns, float(h3["stage_ft"]), cfg
    )
    out.append(
        dict(
            method="H4_transition_confirmed",
            estimate_ft=h3["stage_ft"],
            status="candidate",
            grade=h3["grade"],
            physical_pattern_observed=transition["confirmed"],
            transition_events=transition["events"],
            transition_years=transition["years"],
            joint_events=h3["support"],
            joint_years=h3["years"],
            **base,
        )
    )
    # Explicit negative/sensitivity control: movement toward observed patterns.
    # NEVER promote without a separate independent test against a time-series null.
    out.append(
        dict(
            method="H4_shift_sensitivity",
            estimate_ft=(
                transition["stage_ft"] if transition["confirmed"] else h3["stage_ft"]
            ),
            status="candidate",
            grade="EXPLORATORY",
            physical_pattern_observed=transition["confirmed"],
            transition_events=transition["events"],
            transition_years=transition["years"],
            **base,
        )
    )
    return out


def estimate_research_candidates(
    events: pd.DataFrame,
    profile: pd.DataFrame,
    origin_ft: float,
    turns: pd.DataFrame | None = None,
    cfg: HybridSettings = HybridSettings(),
) -> list[dict]:
    """Full pipeline selection from all eligible, >1-ft processed rises."""
    chosen = capped_events(events, cfg)
    return estimate_selected_events(chosen, profile, origin_ft, turns, cfg)
