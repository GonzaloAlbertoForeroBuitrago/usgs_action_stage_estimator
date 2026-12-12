"""Station-local rising-limb estimates from usgs-stage-peaks 0.3.1 outputs."""

import hashlib
import json
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

EVENT = ["event_row", "flow_start", "flow_peak", "rise_observed_usable", "rise_n"]
LINK = [
    "event_row",
    "time_utc",
    "observation_row",
    "stage_ft",
    "segment_id",
    "gap_before",
    "in_rise",
]
BOUNDARY = ["segment_id", "date_start", "date_peak", "flow_start", "flow_peak"]
STAGE = ["segment_id", "datetime", "Stage_ft"]


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _utc(column):
    times = pd.to_datetime(column, utc=True, format="mixed", errors="raise")
    _check(not times.isna().any(), "Missing observation time")
    return times.astype("datetime64[ns, UTC]")


def _frames(events, stage):
    """Map original start and peak times; never use recession quality for selection."""
    obs = stage[STAGE].reset_index(drop=True)
    ev = events[BOUNDARY].reset_index(drop=True)
    time = _utc(obs.datetime)
    clock = pd.DatetimeIndex(time)
    _check(clock.is_unique and clock.is_monotonic_increasing, "Invalid clock")
    lo = clock.get_indexer(_utc(ev.date_start))
    hi = clock.get_indexer(_utc(ev.date_peak))
    _check(((lo >= 0) & (hi >= lo)).all(), "Invalid rising boundaries")
    _check((lo[1:] >= hi[:-1]).all(), "Duplicate or overlapping rises")
    seg = obs.segment_id.to_numpy()
    _check(not obs.segment_id.isna().any(), "Missing segment")
    for pos in (lo, hi):
        _check(np.array_equal(seg[pos], ev.segment_id), "Boundary segment mismatch")
    h = obs.Stage_ft.to_numpy(float)
    _check(np.isfinite(h).all(), "Missing stage")
    starts = ev.flow_start.to_numpy(float)
    _check(np.allclose(h[lo], starts, rtol=0, atol=1e-9), "Start mismatch")
    peaks = ev.flow_peak.to_numpy(float)
    _check(np.allclose(h[hi], peaks, rtol=0, atol=1e-9), "Peak mismatch")
    ev["event_row"] = np.arange(len(ev))
    ev["rise_n"] = hi - lo + 1
    ev["rise_observed_usable"] = hi > lo
    rows = np.repeat(np.arange(len(ev)), ev.rise_n.to_numpy())
    offsets = np.cumsum(ev.rise_n.to_numpy()) - ev.rise_n.to_numpy()
    pos = lo[rows] + np.arange(len(rows)) - offsets[rows]
    links = obs.iloc[pos].rename(columns={"Stage_ft": "stage_ft"})
    links["time_utc"] = time.iloc[pos].array
    links["event_row"] = rows
    links["observation_row"] = pos
    links["in_rise"] = True
    links["gap_before"] = False
    return ev[EVENT], links[LINK]


def _select(start, peak, usable):
    delta = peak - start
    valid = usable & np.isfinite(start) & np.isfinite(peak)
    keep = valid & (delta > 1)
    for i in np.flatnonzero(valid & (abs(delta - 1) < 1e-10)):
        keep[i] = Decimal(str(float(peak[i]))) - Decimal(str(float(start[i]))) > 1
    ids = np.flatnonzero(keep)
    high = pd.Series(peak[ids]).rank(pct=True).to_numpy() > 0.75
    large = pd.Series(delta[ids]).rank(pct=True).to_numpy() > 0.75
    return len(ids), ids[high | large]


def _bands(ids, value, level, obs, start, peak, low, high):
    """Give one vote to each event at its strongest positive signal in range."""
    valid = (value > 0) & (level >= low) & (level <= high)
    ix = np.flatnonzero(valid & (level >= start[ids]) & (level <= peak[ids]))
    ix = ix[np.lexsort((obs[ix], -level[ix], -value[ix]))]
    first = np.unique(ids[ix], return_index=True)[1]
    ix = ix[np.sort(first)]
    event = ids[ix]
    left = np.clip(level[ix] - 0.5, start[event], peak[event] - 1)
    strength = pd.Series(value[ix]).rank(pct=True).to_numpy()
    return event, left, left + 1, strength


def _joint(rate, accel, size):
    match = np.full(size, -1, dtype=int)
    match[accel[0]] = np.arange(len(accel[0]))
    use = match[rate[0]] >= 0
    j = match[rate[0][use]]
    left = np.maximum(rate[1][use], accel[1][j])
    right = np.minimum(rate[2][use], accel[2][j])
    return rate[0][use], left, right, np.minimum(rate[3][use], accel[3][j])


def _winner(bands, low, high, start, peak, years):
    ids, left, right, weight = bands
    left, right = np.maximum(left, low), np.minimum(right, high)
    ok = right - left > 1e-9
    left, right, weight, ids = left[ok], right[ok], weight[ok], ids[ok]
    edges, inv = np.unique(np.r_[left, right], return_inverse=True)

    def sweep(values):
        return np.cumsum(np.bincount(inv, weights=np.r_[values, -values]))[:-1]

    counts = sweep(np.ones(len(left)))
    strength = sweep(weight)
    valid = np.flatnonzero((np.diff(edges) > 1e-9) & (counts > 0))
    order = np.lexsort((edges[1:][valid], strength[valid], counts[valid]))
    best = valid[order[-1]] if len(valid) else None
    support = int(counts[best]) if best is not None else 0
    if support < 2:
        status = "insufficient_recurring_events" if len(start) else "none_retained"
        return {"status": status, "estimate_ft": None, "support": support}
    level = float((edges[best] + edges[best + 1]) / 2)
    votes = ids[(left <= level) & (level < right)]
    _check(len(np.unique(votes)) == support, "Duplicate event vote")
    return {
        "status": "candidate",
        "estimate_ft": level,
        "support": support,
        "years": len(np.unique(years[votes])),
        "exposed": int(((start <= level) & (peak >= level)).sum()),
        "winning_low_ft": float(edges[best]),
        "winning_high_ft": float(edges[best + 1]),
    }


def _moments(values, ids, rows):
    groups = pd.Series(values).groupby(ids)
    stats = groups.agg(["count", "mean", "var", "skew", pd.Series.kurt]).reindex(rows)
    stats.columns = ["count", "mean", "variance", "skewness", "excess_kurtosis"]
    stats["count"] = stats["count"].fillna(0).astype(int)
    stats.loc[stats.variance == 0, ["skewness", "excess_kurtosis"]] = np.nan
    return stats


def estimate_frames(events, links, *, max_interval_minutes=60.0):
    """Return predictions, event moments and signed derivatives for one station."""
    limit = float(max_interval_minutes)
    _check(np.isfinite(limit) and limit > 0, "Invalid sampling limit")
    _check(list(events) == EVENT and list(links) == LINK, "Unexpected input columns")
    _check(np.array_equal(events.event_row, np.arange(len(events))), "Event order")
    start = events.flow_start.to_numpy(float)
    peak = events.flow_peak.to_numpy(float)
    usable = events.rise_observed_usable.fillna(False).to_numpy(bool)
    eligible, rows = _select(start, peak, usable)
    start, peak = start[rows], peak[rows]
    low = float(np.median(start)) if len(rows) else None
    high = float(np.median(peak)) if len(rows) else None
    rise = links.loc[links.in_rise.eq(True) & links.event_row.isin(rows)]
    n = events.rise_n.to_numpy(int)[rows]
    _check((n >= 2).all(), "Too few observations")
    _check(np.array_equal(rise.event_row, np.repeat(rows, n)), "Broken event links")
    event = np.repeat(np.arange(len(rows)), n)
    time = _utc(rise.time_utc)
    t = time.array.asi8
    h = rise.stage_ft.to_numpy(float)
    _check(np.isfinite(h).all(), "Missing stage")
    ends = n.cumsum() - 1
    _check(np.allclose(h[ends], peak, rtol=0, atol=1e-9), "Peak mismatch")
    _check(np.allclose(h[ends - n + 1], start, rtol=0, atol=1e-9), "Start mismatch")
    years = time.dt.year.to_numpy()[ends]
    seg = rise.segment_id.to_numpy()
    obs = rise.observation_row.to_numpy(int)
    i = np.flatnonzero(event[1:] == event[:-1]) + 1
    dt = t[i] - t[i - 1]
    valid = (dt > 0) & (dt <= limit * 60e9) & (seg[i] == seg[i - 1])
    gap = rise.gap_before.fillna(True).to_numpy(bool)
    valid &= (obs[i] == obs[i - 1] + 1) & ~gap[i]
    _check(valid.all(), "Gap or invalid interval")
    mid = t[i - 1] + dt // 2
    rate = (h[i] - h[i - 1]) / (dt / 3.6e12)
    level = (h[i] + h[i - 1]) / 2
    ids = event[i]
    j = np.flatnonzero(ids[1:] == ids[:-1]) + 1
    elapsed = mid[j] - mid[j - 1]
    _check((elapsed > 0).all(), "Invalid midpoints")
    accel = np.full(len(i), np.nan)
    accel[j] = (rate[j] - rate[j - 1]) / (elapsed / 3.6e12)
    _check(np.isfinite(rate).all() and np.isfinite(accel[j]).all(), "Invalid signal")
    vertex = np.full(len(i), np.nan)
    vertex[j] = h[i[j] - 1]
    names = ["rise_rate", "positive_acceleration", "joint"]
    if len(rows):
        v = _bands(ids, rate, level, obs[i], start, peak, low, high)
        a = _bands(ids, accel, vertex, obs[i], start, peak, low, high)
        signals = [v, a, _joint(v, a, len(rows))]
        predictions = {
            name: _winner(signal, low, high, start, peak, years)
            for name, signal in zip(names, signals, strict=True)
        }
    else:
        empty = {"estimate_ft": None, "status": "none_retained", "support": 0}
        predictions = {name: empty.copy() for name in names}
    centers = np.full(len(i), np.iinfo(np.int64).min, dtype=np.int64)
    centers[j] = mid[j - 1] + elapsed // 2
    derivatives = pd.DataFrame(
        {
            "event_row": rows[ids],
            "to_obs": obs[i],
            "mid_utc": pd.to_datetime(mid, utc=True),
            "rate_ft_h": rate,
            "rate_mid_ft": level,
            "accel_utc": pd.to_datetime(centers, utc=True),
            "accel_ft_h2": accel,
            "accel_vertex_ft": vertex,
        }
    )
    moments = pd.concat(
        [
            _moments(h, rows[event], rows).add_prefix("stage_"),
            _moments(rate, rows[ids], rows).add_prefix("rate_"),
            _moments(accel, rows[ids], rows).add_prefix("accel_"),
        ],
        axis=1,
    )
    moments.index.name = "event_row"
    summary = {
        "rule": "OR_strict",
        "eligible": eligible,
        "retained": len(rows),
        "range_low_ft": low,
        "range_high_ft": high,
        **predictions,
    }
    return summary, moments, derivatives


def _read_table(folder, name, columns, manifest):
    path = folder / name
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        _check(digest == manifest["output_files"][name]["sha256"], "Checksum mismatch")
        stream.seek(0)
        return pd.read_parquet(stream, engine="pyarrow", columns=columns)[columns]


def estimate_station(folder):
    """Read verified 0.3.1 event data or a derived, checksummed limb inventory."""
    root = Path(folder).expanduser()
    if (root / "processing_manifest.json").is_file():
        meta = json.loads((root / "processing_manifest.json").read_bytes())
        src = json.loads((root / "source_provenance.json").read_bytes())
        detector = src["processing_package"]
        _check(meta["package"] == detector == "usgs-stage-peaks", "Wrong detector")
        _check(src["processing_version"] == "0.3.1", "Expected detector 0.3.1")
        _check(meta["site_id"] == src["site_id"], "Station mismatch")
        _check(meta["parameters"] == src["parameters"], "Parameter mismatch")
        ev = pd.read_parquet(root / "detected_events.parquet", columns=BOUNDARY)
        obs = pd.read_parquet(root / "filtered_stage.parquet", columns=STAGE)
        _check(len(ev) == meta["counts"]["detected_events"], "Event count")
        _check(len(obs) == meta["counts"]["observations"], "Observation count")
        events, links = _frames(ev, obs)
        limit = meta["parameters"]["max_interval_minutes"]
    else:
        meta = json.loads((root / "summary.json").read_bytes())
        _check(meta["contract"] == "p00-031-limbs-r1", "Unknown inventory")
        _check(meta["status"] == "PASS" and meta["source_hashes_unchanged"], "Audit")
        _check(meta["detector_version_from_provenance"] == "0.3.1", "Wrong detector")
        events = _read_table(root, "01_events.parquet", EVENT, meta)
        links = _read_table(root, "02_limb_links.parquet", LINK, meta)
        _check(len(events) == meta["inventory_events"], "Inventory count")
        limit = meta["max_interval_minutes"]
    site = meta["site_id"]
    _check(isinstance(site, str) and site.isascii() and site.isdigit(), "Station ID")
    result, stats, data = estimate_frames(events, links, max_interval_minutes=limit)
    return {"site_id": site, **result}, stats, data
