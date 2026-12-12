#!/usr/bin/env python3
"""E03-V16: reference-free DP1 recurrence selection + extreme-P90 guard.

Reprocesses SAVED rising-limb window scores. No USGS downloads, derivative
recalculation, NOAA-informed feature selection, or changes to source files.

DP1 is explicitly defined here as the archived three-case *highest-two*
concentration selector: one candidate -> that candidate; two -> higher
independent-event recurrence; three or more -> compare ONLY the two highest
stage concentrations and select the one with more recurrence (higher stage
breaks ties). This implementation must be regression-checked against the
specific V16 DP1 contract before merging into a production workflow.

The optional extreme-P90 guard triggers only for a weakly supported DP1
candidate ABOVE the P90 of historically observed peak stages (> 1 ft events).
It can replace that candidate only with a demonstrably recurrent alternative
below P90, using no NOAA reference information.

Requirements: Python >=3.11; numpy, pandas, matplotlib; pyarrow for Parquet.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
from typing import Iterable

import numpy as np
import pandas as pd

VERSION = "E03-V16-DP1-extreme-P90-guard-r1"

EVENT_ALIASES = {
    "event_id": ("event_id", "event_key", "peak_event_id", "event_uid"),
    "event_peak_stage_ft": ("event_peak_stage_ft", "peak_stage_ft", "flow_peak", "stage_peak_ft"),
    "event_start_stage_ft": ("event_start_stage_ft", "start_stage_ft", "flow_start", "stage_start_ft"),
    "event_rise_ft": ("event_rise_ft", "rise_ft", "peak_minus_start_ft", "stage_rise_ft"),
}
WINDOW_ALIASES = {
    "event_id": EVENT_ALIASES["event_id"],
    "window_lower_ft": ("window_lower_ft", "stage_lower_ft", "lower_ft", "lower_stage_ft"),
    "window_upper_ft": ("window_upper_ft", "stage_upper_ft", "upper_ft", "upper_stage_ft"),
    "first_score": ("mean_first_ft_hr", "first_rate", "first_rate_ft_hr", "mean_first_rate_ft_hr"),
    "second_score": (
        "cumulative_positive_second_ft_hr", "second_cumulative", "second_v1_cumulative",
        "cumulative_acceleration_ft_hr", "positive_second_ft_hr",
    ),
}
SITE_ALIASES = {
    "state": ("state", "STATE"),
    "site_id": ("site_id", "usgs_site_id", "station_id", "site_no"),
}


@dataclass(frozen=True)
class Settings:
    min_event_rise_ft: float = 1.0
    event_sample_margin: float = 0.15
    event_sample_confidence_z: float = 1.96
    score_quantile: float = 0.50
    score_floor_mode: str = "all_windows"
    guard_peak_quantile: float = 0.90
    guard_support_fraction: float = 0.15
    min_joint_events: int = 2
    stage_resolution_ft: float = 0.01


def read_table(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype={"site_id": "string"}, low_memory=False)
    if path.suffix.lower() in (".parquet", ".pq"):
        try:
            return pd.read_parquet(path)
        except ImportError as exc:
            raise RuntimeError("Parquet requires pyarrow: python -m pip install pyarrow") from exc
    raise ValueError(f"Expected CSV/Parquet file: {path}")


def normalize_columns(raw: pd.DataFrame, aliases: dict, *, path: str) -> pd.DataFrame:
    lowered = {str(c).lower(): str(c) for c in raw.columns}
    rename = {}
    for canonical, candidates in aliases.items():
        match = next((lowered[c.lower()] for c in candidates if c.lower() in lowered), None)
        if match is not None:
            rename[match] = canonical
    frame = raw.rename(columns=rename).copy()
    return frame


def check_columns(frame: pd.DataFrame, expected: Iterable[str], path: str) -> None:
    missing = [col for col in expected if col not in frame]
    if missing:
        raise ValueError(f"{path}: missing {missing}. Available: {list(frame.columns)}")


def standardize_events(raw: pd.DataFrame, path: str) -> pd.DataFrame:
    df = normalize_columns(raw, EVENT_ALIASES | SITE_ALIASES, path=path)
    check_columns(df, ["event_id", "event_peak_stage_ft"], path)
    if "event_rise_ft" not in df.columns:
        check_columns(df, ["event_start_stage_ft"], path)
        df["event_rise_ft"] = pd.to_numeric(df.event_peak_stage_ft, errors="coerce") - pd.to_numeric(
            df.event_start_stage_ft, errors="coerce"
        )
    df["event_id"] = df.event_id.astype("string")
    for c in ("event_peak_stage_ft", "event_rise_ft"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def standardize_windows(raw: pd.DataFrame, path: str) -> pd.DataFrame:
    df = normalize_columns(raw, WINDOW_ALIASES | SITE_ALIASES, path=path)
    check_columns(df, ["event_id", "window_lower_ft", "window_upper_ft", "first_score", "second_score"], path)
    df["event_id"] = df.event_id.astype("string")
    for c in ("window_lower_ft", "window_upper_ft", "first_score", "second_score"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def candidate_k(n: int, settings: Settings) -> int:
    """Finite-population planning heuristic; NOT a significance test.

    n=200, margin=.15 -> k=36; n=10 -> k=9. The formula assumes a random
    proportion estimate; choosing largest events is purposive, so the
    purported confidence margin MUST NOT be used as a statistical claim.
    """
    if n <= 0:
        return 0
    z2q = settings.event_sample_confidence_z ** 2 * 0.25
    k = math.ceil((n * z2q) / (settings.event_sample_margin ** 2 * (n - 1) + z2q))
    return min(n, max(settings.min_joint_events, k))


def high_event_selection(events: pd.DataFrame, settings: Settings) -> tuple[pd.DataFrame, pd.DataFrame]:
    e = events.loc[
        events.event_rise_ft.gt(settings.min_event_rise_ft)
        & np.isfinite(events.event_rise_ft)
        & np.isfinite(events.event_peak_stage_ft)
        & events.event_id.notna()
    ].copy()
    if e.event_id.duplicated().any():
        raise ValueError("Event IDs are not unique within station. Refuse to double-count flood events.")
    k = candidate_k(len(e), settings)
    e.sort_values(["event_rise_ft", "event_peak_stage_ft", "event_id"], ascending=[False, False, True],
                  kind="mergesort", inplace=True)
    e["event_rise_rank"] = np.arange(1, len(e) + 1)
    e["selected_high_event"] = e.event_rise_rank.le(k)
    return e, e.loc[e.selected_high_event].copy()


def merged_intervals(intervals: Iterable[tuple[float, float]], tolerance: float = 1e-10) -> list[tuple[float, float]]:
    sorted_pairs = sorted((float(a), float(b)) for a, b in intervals if np.isfinite(a) and np.isfinite(b) and b > a)
    merged: list[list[float]] = []
    for low, high in sorted_pairs:
        if merged and low <= merged[-1][1] + tolerance:
            merged[-1][1] = max(high, merged[-1][1])
        else:
            merged.append([low, high])
    return [(p[0], p[1]) for p in merged]


def overlapping_intervals(left: list[tuple[float, float]], right: list[tuple[float, float]]):
    a, b = 0, 0
    result = []
    while a < len(left) and b < len(right):
        low = max(left[a][0], right[b][0]); high = min(left[a][1], right[b][1])
        if high > low + 1e-10:
            result.append((low, high))
        if left[a][1] < right[b][1] - 1e-10:
            a += 1
        elif right[b][1] < left[a][1] - 1e-10:
            b += 1
        else:
            a += 1; b += 1
    return merged_intervals(result)


def quantized_interval(lo: float, hi: float, resolution: float) -> tuple[int, int]:
    # integer tick rounding prevents floating-point micro-peaks.
    return (int(round(lo / resolution)), int(round(hi / resolution)))


def stage_segments(event_intervals: dict[str, list[tuple[float, float]]],
                   stage_resolution_ft: float) -> pd.DataFrame:
    """Exact sweep of unique event contributions on the stage axis."""
    delta: Counter[int] = Counter()
    for _, ranges in event_intervals.items():
        merged = merged_intervals(ranges)
        for lo, hi in merged:
            a, b = quantized_interval(lo, hi, stage_resolution_ft)
            if b > a:
                delta[a] += 1; delta[b] -= 1
    if not delta:
        return pd.DataFrame(columns=["stage_lower_ft", "stage_upper_ft", "joint_events"])
    ticks = sorted(delta)
    running = 0
    segments = []
    for i, tick in enumerate(ticks[:-1]):
        running += delta[tick]
        next_tick = ticks[i + 1]
        if running > 0 and next_tick > tick:
            segments.append((tick * stage_resolution_ft, next_tick * stage_resolution_ft, running))
    return pd.DataFrame(segments, columns=["stage_lower_ft", "stage_upper_ft", "joint_events"])


def find_concentration_peaks(segments: pd.DataFrame, min_joint_events: int) -> pd.DataFrame:
    """Merge same-height recurrence plateaus; retain supported local maxima."""
    cols = ["stage_lower_ft", "stage_upper_ft", "stage_center_ft", "region_width_ft", "joint_events"]
    if segments.empty:
        return pd.DataFrame(columns=cols)
    ordered = segments.sort_values("stage_lower_ft", kind="mergesort").reset_index(drop=True)
    plateaus = []
    for r in ordered.itertuples(index=False):
        if (plateaus and int(r.joint_events) == plateaus[-1][2]
                and abs(r.stage_lower_ft - plateaus[-1][1]) <= 1e-8):
            plateaus[-1][1] = float(r.stage_upper_ft)
        else:
            plateaus.append([float(r.stage_lower_ft), float(r.stage_upper_ft), int(r.joint_events)])
    peaks = []
    for i, (low, high, n) in enumerate(plateaus):
        if n < min_joint_events:
            continue
        before = plateaus[i - 1][2] if i and abs(plateaus[i - 1][1] - low) <= 1e-8 else 0
        after = plateaus[i + 1][2] if i + 1 < len(plateaus) and abs(high - plateaus[i + 1][0]) <= 1e-8 else 0
        if n >= before and n >= after and (n > before or n > after):
            peaks.append((low, high, (low + high) / 2, high - low, n))
    return pd.DataFrame(peaks, columns=cols).sort_values(
        ["stage_center_ft", "joint_events"], ascending=[False, False], kind="mergesort"
    ).reset_index(drop=True)


def select_dp1(peaks: pd.DataFrame) -> pd.Series | None:
    """Archived 1 / 2 / 3+ highest-two decision, independent of NOAA."""
    if peaks.empty:
        return None
    top2 = peaks.sort_values(["stage_center_ft", "joint_events"], ascending=[False, False],
                             kind="mergesort").head(2)
    chosen = top2.sort_values(["joint_events", "stage_center_ft"], ascending=[False, False],
                              kind="mergesort").iloc[0]
    return chosen


def prepare_event_intervals(windows: pd.DataFrame, selection: pd.DataFrame, settings: Settings):
    chosen = windows.loc[windows.event_id.isin(selection.event_id)].copy()
    valid = (np.isfinite(chosen.window_lower_ft) & np.isfinite(chosen.window_upper_ft)
             & chosen.window_upper_ft.gt(chosen.window_lower_ft)
             & np.isfinite(chosen.first_score) & np.isfinite(chosen.second_score)
             & chosen.first_score.ge(0) & chosen.second_score.ge(0))
    chosen = chosen.loc[valid].copy()
    if chosen.empty:
        return {}, pd.DataFrame(), {"score_floor_first": None, "score_floor_second": None,
                                    "usable_events": 0, "valid_windows": 0}
    maxima = chosen.groupby("event_id", observed=True)[["first_score", "second_score"]].max()
    # all_windows faithfully implements a station-wide upper-P50 score filter.
    # event_maxima is an optional sensitivity analysis against overlap weighting.
    scores = chosen if settings.score_floor_mode == "all_windows" else maxima
    first_floor = float(scores.first_score.quantile(settings.score_quantile))
    second_floor = float(scores.second_score.quantile(settings.score_quantile))
    high_first = chosen.first_score.gt(first_floor)
    high_second = chosen.second_score.gt(second_floor)
    chosen["high_first"] = high_first
    chosen["high_second"] = high_second
    joint = {}
    for eid, group in chosen.groupby("event_id", sort=False):
        f = merged_intervals(zip(group.loc[group.high_first, "window_lower_ft"],
                                 group.loc[group.high_first, "window_upper_ft"]))
        s = merged_intervals(zip(group.loc[group.high_second, "window_lower_ft"],
                                 group.loc[group.high_second, "window_upper_ft"]))
        overlap = overlapping_intervals(f, s)
        if overlap:
            joint[str(eid)] = overlap
    return joint, chosen, {"score_floor_first": first_floor, "score_floor_second": second_floor,
                           "usable_events": int(maxima.shape[0]), "valid_windows": int(len(chosen)),
                           "events_high_joint": len(joint)}


def wilson_interval(supporting_events: int, selected_events: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson interval; assumes event IDs are approximately independent."""
    if selected_events < 1:
        return float("nan"), float("nan")
    p = supporting_events / selected_events
    z2 = z*z
    denominator = 1 + z2/selected_events
    center = (p + z2/(2*selected_events)) / denominator
    half = z * math.sqrt((p*(1-p) + z2/(4*selected_events)) / selected_events) / denominator
    return max(0, center-half), min(1, center+half)


def calc_station(events: pd.DataFrame, windows: pd.DataFrame, settings: Settings) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    eligible, higher = high_event_selection(events, settings)
    record = {
        "eligible_events": int(len(eligible)),
        "selected_higher_events": int(len(higher)),
        "selected_fraction": round(len(higher) / len(eligible), 8) if len(eligible) else None,
        "historical_peak_p90_ft": float(eligible.event_peak_stage_ft.quantile(settings.guard_peak_quantile)) if len(eligible) else None,
        "sample_size_is_significance_test": False,
    }
    if higher.empty:
        return record | {"status": "no_eligible_events", "guard_status": "not_evaluated"}, eligible, pd.DataFrame()
    joint, valid_windows, details = prepare_event_intervals(windows, higher, settings)
    record.update(details)
    if not joint:
        return record | {"status": "no_joint_intervals", "guard_status": "not_evaluated"}, eligible, pd.DataFrame()
    segments = stage_segments(joint, settings.stage_resolution_ft)
    concentrations = find_concentration_peaks(segments, settings.min_joint_events)
    if concentrations.empty:
        return record | {"status": "insufficient_joint_recurrence", "guard_status": "not_evaluated"}, eligible, concentrations
    concentrations = concentrations.copy()
    concentrations["rank_stage_desc"] = np.arange(1, len(concentrations) + 1)
    concentrations["recurrence_fraction_selected"] = concentrations.joint_events / len(higher)
    ci = [wilson_interval(int(n), len(higher)) for n in concentrations.joint_events]
    concentrations["recurrence_wilson95_low"] = [a for a, _ in ci]
    concentrations["recurrence_wilson95_high"] = [b for _, b in ci]
    p90 = record["historical_peak_p90_ft"]
    concentrations["above_peak_p90"] = concentrations.stage_center_ft.gt(p90)
    raw = select_dp1(concentrations)
    assert raw is not None
    minimum_support = max(settings.min_joint_events, math.ceil(settings.guard_support_fraction * len(higher)))
    selected = raw
    guard_status = "within_p90"
    weak_extreme = bool(raw.stage_center_ft > p90 and int(raw.joint_events) < minimum_support)
    if raw.stage_center_ft > p90 and not weak_extreme:
        guard_status = "above_p90_with_sufficient_recurrence"
    if weak_extreme:
        allowed = concentrations.loc[concentrations.stage_center_ft.le(p90) &
                                     concentrations.joint_events.ge(minimum_support)]
        alternative = select_dp1(allowed)
        if alternative is not None:
            selected = alternative
            guard_status = "replaced_weak_extreme"
        else:
            guard_status = "weak_extreme_no_supported_alternative"
    record.update({
        "status": "completed", "concentrations": int(len(concentrations)),
        "dp1_stage_ft": float(raw.stage_center_ft),
        "dp1_joint_events": int(raw.joint_events),
        "dp1_region_low_ft": float(raw.stage_lower_ft),
        "dp1_region_high_ft": float(raw.stage_upper_ft),
        "guarded_stage_ft": float(selected.stage_center_ft),
        "guarded_joint_events": int(selected.joint_events),
        "guarded_region_low_ft": float(selected.stage_lower_ft),
        "guarded_region_high_ft": float(selected.stage_upper_ft),
        "guard_required_joint_events": minimum_support,
        "guard_status": guard_status,
        "guard_changed_candidate": bool(selected.stage_center_ft != raw.stage_center_ft),
    })
    return record, eligible, concentrations


def locate_site_from_path(path: Path) -> tuple[str, str]:
    return path.parent.parent.name.upper(), path.parent.name


def station_tasks(args) -> list[tuple[str, str, Path, Path]]:
    if args.events or args.windows:
        if not (args.events and args.windows):
            raise ValueError("Supply --events AND --windows, or --input-root")
        epath, wpath = Path(args.events), Path(args.windows)
        raw = standardize_events(read_table(epath), str(epath))
        win = standardize_windows(read_table(wpath), str(wpath))
        # File mode expects ONE site. For national data prefer --input-root.
        if args.state and args.site_id:
            state, site = args.state.upper(), args.site_id
        else:
            check_columns(raw, ["state", "site_id"], str(epath))
            sites = raw[["state", "site_id"]].drop_duplicates()
            if len(sites) != 1:
                raise ValueError("--events/--windows mode requires one station or --state + --site-id")
            state, site = str(sites.iloc[0].state).upper(), str(sites.iloc[0].site_id)
        # Cached data handled separately, indicated by exact paths.
        return [(state, site, epath, wpath)]
    if not args.input_root:
        raise ValueError("Supply --input-root OR both --events and --windows")
    root = Path(args.input_root).expanduser()
    candidates = sorted({*root.rglob("03_window_profiles.parquet"), *root.rglob("03_window_profiles.csv"),
                         *root.rglob("window_profiles.parquet"), *root.rglob("window_profiles.csv")})
    tasks = []
    for window in candidates:
        # Require STATE/SITE/FILENAME under --input-root; ignore loose pilot files.
        if len(window.relative_to(root).parts) < 3:
            continue
        event = next((window.with_name(name) for name in ("01_event_inventory.parquet", "01_event_inventory.csv",
                                                          "event_inventory.parquet", "event_inventory.csv")
                      if window.with_name(name).exists()), None)
        if event is None:
            continue
        state, site = locate_site_from_path(window)
        if args.state and state != args.state.upper():
            continue
        if args.site_id and str(site) != str(args.site_id):
            continue
        tasks.append((state, site, event, window))
    return tasks[:args.limit] if args.limit else tasks


def read_references(path: Path | None) -> pd.DataFrame:
    if not path:
        return pd.DataFrame(columns=["state", "site_id", "action_stage_ft"])
    ref = normalize_columns(read_table(path), SITE_ALIASES, path=str(path))
    check_columns(ref, ["state", "site_id", "action_stage_ft"], str(path))
    ref["state"] = ref.state.astype("string").str.upper()
    ref["site_id"] = ref.site_id.astype("string")
    ref["action_stage_ft"] = pd.to_numeric(ref.action_stage_ft, errors="coerce")
    ref = ref[["state", "site_id", "action_stage_ft"]].drop_duplicates()
    if ref.duplicated(["state", "site_id"]).any():
        raise ValueError("Multiple incompatible NOAA references per station")
    return ref


def read_baseline(path: Path | None, stage_col: str | None, method: str | None) -> pd.DataFrame:
    if not path:
        return pd.DataFrame(columns=["state", "site_id", "baseline_stage_ft"])
    frame = normalize_columns(read_table(path), SITE_ALIASES, path=str(path))
    check_columns(frame, ["state", "site_id"], str(path))
    if method is not None:
        check_columns(frame, ["method"], str(path))
        frame = frame.loc[frame.method.astype(str).eq(method)].copy()
    if stage_col is None:
        stage_col = next((c for c in ("candidate_stage_ft", "estimated_stage_ft", "selected_stage_ft",
                                       "dp1_stage_ft", "guarded_stage_ft", "max_stage_ft")
                          if c in frame.columns), None)
    if stage_col is None or stage_col not in frame.columns:
        raise ValueError(f"Baseline: specify --baseline-stage-col. Available: {list(frame.columns)}")
    frame = frame[["state", "site_id", stage_col]].rename(columns={stage_col: "baseline_stage_ft"})
    frame["state"] = frame.state.astype("string").str.upper()
    frame["site_id"] = frame.site_id.astype("string")
    frame["baseline_stage_ft"] = pd.to_numeric(frame.baseline_stage_ft, errors="coerce")
    if frame.duplicated(["state", "site_id"]).any():
        raise ValueError("Baseline has duplicate stations; filter by --baseline-method or supply unique site rows")
    return frame


def evaluate(stage: pd.Series, reference: pd.Series) -> pd.Series:
    return pd.to_numeric(stage, errors="coerce") - pd.to_numeric(reference, errors="coerce")


def histogram_bins(error: pd.Series, name: str) -> pd.DataFrame:
    e = pd.to_numeric(error, errors="coerce").dropna()
    if e.empty:
        return pd.DataFrame(columns=["method", "bin_low_ft", "bin_high_ft", "stations"])
    lo = min(-6, int(math.floor(e.min())))
    hi = max(6, int(math.ceil(e.max())))
    edges = np.arange(lo, hi + 2, 1.0)
    counts, b = np.histogram(e, bins=edges)
    return pd.DataFrame({"method": name, "bin_low_ft": b[:-1], "bin_high_ft": b[1:], "stations": counts})


def describe_error(e: pd.Series, name: str) -> dict:
    e = pd.to_numeric(e, errors="coerce").dropna()
    if e.empty:
        return {"method": name, "evaluated_stations": 0}
    return {
        "method": name, "evaluated_stations": len(e), "min_error_ft": float(e.min()),
        "max_error_ft": float(e.max()), "mean_error_ft": float(e.mean()),
        "median_error_ft": float(e.median()),
        "below_minus_5": int((e < -5).sum()),
        "minus_5_to_0": int(((e >= -5) & (e < 0)).sum()),
        "exactly_zero": int((e == 0).sum()),
        "zero_to_plus_5": int(((e > 0) & (e <= 5)).sum()),
        "above_plus_5": int((e > 5).sum()),
        "within_plus_minus_5": int((e.abs() <= 5).sum()),
        "within_minus_5_to_0": int(((e >= -5) & (e <= 0)).sum()),
        "p05_ft": float(e.quantile(.05)), "p25_ft": float(e.quantile(.25)),
        "p75_ft": float(e.quantile(.75)), "p95_ft": float(e.quantile(.95)),
    }


def plot_errors(df: pd.DataFrame, out: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    cols = [("dp1_error_ft", "DP1 unguarded"), ("guarded_error_ft", "DP1 + extreme P90")]
    if "baseline_error_ft" in df.columns and df.baseline_error_ft.notna().any():
        cols.insert(0, ("baseline_error_ft", "Previous V16 baseline"))
    series = [(df[c].dropna().astype(float), label) for c, label in cols]
    if not any(len(x) for x, _ in series):
        return
    all_values = np.concatenate([x.to_numpy() for x, _ in series if len(x)])
    edges = np.arange(math.floor(all_values.min()), math.ceil(all_values.max()) + 2, 1)
    fig, ax = plt.subplots(figsize=(12, 6.5))
    for x, label in series:
        if len(x):
            counts, b = np.histogram(x, bins=edges)
            ax.plot(b[:-1] + 0.5, counts, marker="o", markersize=2.2, linewidth=1.5, label=label)
    ax.axvspan(-5, 0, alpha=.08, label="Desired band [-5, 0] ft")
    ax.axvline(-5, color="0.5", linestyle="--", linewidth=1)
    ax.axvline(0, color="0.5", linestyle="--", linewidth=1)
    ax.set_xlabel("Selected stage - NOAA Action Stage (ft)")
    ax.set_ylabel("Station count in each 1-ft bin")
    ax.set_title("E03-V16 DP1 vs. DP1 + extreme-P90 guard | signed errors")
    ax.grid(alpha=.20)
    ax.legend(loc="best")
    fig.tight_layout()
    fig.savefig(out / "signed_error_distribution_full.png", dpi=170)
    ax.set_xlim(-20, 10)
    fig.savefig(out / "signed_error_distribution_minus20_plus10.png", dpi=170)
    plt.close(fig)


def save_outputs(stations: list[dict], event_records: list[pd.DataFrame],
                 region_records: list[pd.DataFrame], refs: pd.DataFrame, baseline: pd.DataFrame,
                 settings: Settings, output: Path, problems: list[dict], args) -> None:
    output.mkdir(parents=True, exist_ok=True)
    station_df = pd.DataFrame(stations)
    if station_df.empty:
        raise RuntimeError("No stations were processed; see --input-root and file names")
    station_df["site_id"] = station_df.site_id.astype("string")
    station_df["state"] = station_df.state.astype("string").str.upper()
    station_df = station_df.merge(refs, on=["state", "site_id"], how="left", validate="one_to_one")
    station_df = station_df.merge(baseline, on=["state", "site_id"], how="left", validate="one_to_one")
    for stage_col, err_col in (("dp1_stage_ft", "dp1_error_ft"),
                               ("guarded_stage_ft", "guarded_error_ft"),
                               ("baseline_stage_ft", "baseline_error_ft")):
        station_df[err_col] = evaluate(station_df.get(stage_col, pd.Series(dtype="float64")),
                                      station_df.action_stage_ft)
    station_df.sort_values(["state", "site_id"], inplace=True)
    station_df.to_csv(output / "01_station_candidates_and_errors.csv", index=False)
    if event_records:
        pd.concat(event_records, ignore_index=True).to_csv(output / "02_event_selection.csv", index=False)
    if region_records:
        pd.concat(region_records, ignore_index=True).to_csv(output / "03_all_candidate_regions.csv", index=False)
    pairs = [("dp1_error_ft", "dp1"), ("guarded_error_ft", "dp1_extreme_p90_guard")]
    if station_df.baseline_error_ft.notna().any():
        pairs.insert(0, ("baseline_error_ft", "v16_baseline"))
    summary = pd.DataFrame([describe_error(station_df[e], title) for e, title in pairs])
    summary.to_csv(output / "04_error_extremes_and_counts.csv", index=False)
    hist = pd.concat([histogram_bins(station_df[e], title) for e, title in pairs], ignore_index=True)
    hist.to_csv(output / "05_signed_error_1ft_histogram.csv", index=False)
    valid = station_df.dropna(subset=["dp1_error_ft", "guarded_error_ft"])
    transitions = {
        "paired_stations": len(valid),
        "recovered_into_plusminus5": int(((valid.dp1_error_ft.abs() > 5) & (valid.guarded_error_ft.abs() <= 5)).sum()),
        "regressed_outside_plusminus5": int(((valid.dp1_error_ft.abs() <= 5) & (valid.guarded_error_ft.abs() > 5)).sum()),
        "improved_abs_distance": int((valid.guarded_error_ft.abs() < valid.dp1_error_ft.abs()).sum()),
        "worsened_abs_distance": int((valid.guarded_error_ft.abs() > valid.dp1_error_ft.abs()).sum()),
        "guard_replacements": int(station_df.get("guard_changed_candidate", pd.Series(dtype="bool")).fillna(False).sum()),
    }
    (output / "06_paired_transitions.json").write_text(json.dumps(transitions, indent=2) + "\n")
    pd.DataFrame(problems, columns=["state", "site_id", "error"]).to_csv(output / "07_station_processing_issues.csv", index=False)
    manifest = {
        "version": VERSION, "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "settings": asdict(settings), "source_root": args.input_root,
        "single_events": args.events, "single_windows": args.windows,
        "reference_file_evaluation_only": args.reference,
        "baseline_file_evaluation_only": args.baseline,
        "baseline_method": args.baseline_method,
        "baseline_stage_col": args.baseline_stage_col,
        "noaa_used_in_candidate_selection": False,
        "selection_uses_historical_event_peak_p90_not_noaa_p90": True,
        "higher_event_count_is_heuristic_not_significance_test": True,
        "stage_measure_is_rate_of_rise_not_stream_velocity": True,
        "stations_processed": len(station_df), "status_counts": station_df.status.value_counts(dropna=False).to_dict(),
        "transitions": transitions,
    }
    (output / "08_run_manifest.json").write_text(json.dumps(manifest, indent=2, default=str) + "\n")
    plot_errors(station_df, output)
    print("\nSTATION STATUS:", manifest["status_counts"])
    print("\nSIGNED ERROR SUMMARY (ft):")
    print(summary.to_string(index=False))
    print("\nPAIRED TRANSITIONS:", transitions)
    print("Output:", output.resolve())


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input-root", help="Recursive V8/V16 station folders containing 01_event_inventory and 03_window_profiles")
    p.add_argument("--events", help="One-station event inventory CSV/Parquet")
    p.add_argument("--windows", help="One-station saved window profile CSV/Parquet")
    p.add_argument("--state", help="Optional station filter or label")
    p.add_argument("--site-id", help="Optional station filter or label")
    p.add_argument("--reference", help="Optional NOAA stage table, used ONLY AFTER candidate selection")
    p.add_argument("--baseline", help="Optional prior V16 station-level CSV/Parquet, evaluation only")
    p.add_argument("--baseline-stage-col", help="Stage column to read from --baseline")
    p.add_argument("--baseline-method", help="Filter baseline rows by value in the method column")
    p.add_argument("--output", default="outputs/action_stage_estimator/E03/v16_dp1_extreme_p90_guard_r1")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--stage-resolution-ft", type=float, default=.01)
    p.add_argument("--score-quantile", type=float, default=.50)
    p.add_argument("--score-floor-mode", choices=("all_windows", "event_maxima"),
                   default="all_windows", help="P50 over all windows (archived) or event maxima (sensitivity)")
    p.add_argument("--guard-support-fraction", type=float, default=.15)
    p.add_argument("--event-sample-margin", type=float, default=.15)
    p.add_argument("--min-joint-events", type=int, default=2)
    p.add_argument("--strict", action="store_true", help="Fail rather than report a station error and continue")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    settings = Settings(stage_resolution_ft=args.stage_resolution_ft, score_quantile=args.score_quantile,
                        score_floor_mode=args.score_floor_mode,
                        guard_support_fraction=args.guard_support_fraction,
                        event_sample_margin=args.event_sample_margin,
                        min_joint_events=args.min_joint_events)
    if not (0 < settings.score_quantile < 1 and 0 < settings.event_sample_margin < 1 and
            0 < settings.guard_support_fraction <= 1 and settings.min_joint_events >= 2 and
            settings.stage_resolution_ft > 0):
        raise ValueError("Invalid quantile, confidence margin, support, or stage resolution")
    tasks = station_tasks(args)
    print(f"DP1 + extreme-P90 guard | stations scheduled: {len(tasks)}")
    records: list[dict] = []
    events_out: list[pd.DataFrame] = []
    regions_out: list[pd.DataFrame] = []
    errors = []
    for i, (state, site, ep, wp) in enumerate(tasks, 1):
        try:
            event_frame = standardize_events(read_table(ep), str(ep))
            window_frame = standardize_windows(read_table(wp), str(wp))
            if "site_id" in event_frame:
                event_frame = event_frame.loc[event_frame.site_id.astype(str).eq(str(site))]
            if "site_id" in window_frame:
                window_frame = window_frame.loc[window_frame.site_id.astype(str).eq(str(site))]
            record, eligible, regions = calc_station(event_frame, window_frame, settings)
            record.update({"state": state, "site_id": str(site), "event_inventory_source": str(ep),
                           "window_profiles_source": str(wp)})
            records.append(record)
            if not eligible.empty:
                eligible["site_id"] = str(site)
                eligible["state"] = str(state)
                events_out.append(eligible)
            if not regions.empty:
                regions["site_id"] = str(site)
                regions["state"] = str(state)
                regions_out.append(regions)
            print(f"[{i}/{len(tasks)}] {state}/{site}: {record['status']}; eligible={record['eligible_events']}; "
                  f"retained={record['selected_higher_events']}; guard={record['guard_status']}", flush=True)
        except Exception as exc:
            errors.append({"state": state, "site_id": str(site), "error": f"{type(exc).__name__}: {exc}"})
            records.append({"state": state, "site_id": str(site), "status": "failed", "guard_status": "not_evaluated"})
            print(f"[{i}/{len(tasks)}] {state}/{site}: FAIL {type(exc).__name__}: {exc}", file=sys.stderr)
            if args.strict:
                raise
    output = Path(args.output).expanduser()
    if not records:
        raise RuntimeError("No matching station files; run --help and inspect --input-root")
    save_outputs(records, events_out, regions_out,
                 read_references(Path(args.reference)) if args.reference else read_references(None),
                 read_baseline(Path(args.baseline) if args.baseline else None,
                               args.baseline_stage_col, args.baseline_method),
                 settings, output, errors, args)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
