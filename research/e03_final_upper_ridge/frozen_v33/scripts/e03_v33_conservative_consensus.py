#!/usr/bin/env python3
"""E03-V33-R1: frozen NOAA-free V27/V20 consensus + separate evaluation.

Research-only. All stage selection is a fixed, predeclared 75/25 weighted stage
proxy. Does not recalculate or alter USGS rising-limb derivatives.

Source: frozen E03-V31 NATIONAL_REUSABLE_RESULTS_WITH_SIGNED.zip.
Two trust domains are deliberately disjoint:
    predict() reads only REFERENCE_FREE members of the source ZIP.
    evaluate() reads NOAA reference rows only after saved predictions exist.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

VERSION = "E03-V33-CONSERVATIVE-FROZEN-75-25-R1"
FROZEN_SHA256 = "13c1653443235e3f57f70c0aa27dc50cefb5426a03f917efd283d71e4cf2e941"
DEFAULT_SOURCE = Path("tmp_work/e03_v31_NATIONAL_REUSABLE_RESULTS_WITH_SIGNED.zip")
DEFAULT_OUTPUT = Path("tmp_work/V33_CONSERVATIVE_CONSENSUS_R1_RESULTS")
DEFAULT_PACKAGE = Path("tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip")
BASE_MEMBER = "REFERENCE_FREE/V31/01_reference_free_national_predictions.csv.gz"
NESTED_ATLAS_MEMBER = "REFERENCE_FREE/INPUTS/V31_MULTISIGNAL_ATLAS.zip"
NESTED_V27_MEMBER = "REFERENCE_FREE/INPUTS/V27_FULL_SPECTRUM_NOAA_FREE.zip"
CANDIDATE_MEMBER = "02_ALL_reference_free_candidate_methods.csv.gz"
FROZEN_V27_MEMBER = "01_reference_free_national_predictions.csv.gz"
EVAL_MEMBER = "EVALUATION_ONLY/02_all_strict_station_errors_EVALUATION_ONLY.csv.gz"
V20_TYPE = "V20_stage_bin_p75_all"
W_V27 = 0.75
W_V20 = 0.25
KEYS = ["state", "site_id"]
FROZEN_COUNTS = {
    "scheduled_stations": 3717,
    "v20_p75_source_stations": 3523,
    "strict_cohort_stations": 3163,
    "v27_valid_in_strict_cohort": 3120,
    "v27_preferred_minus5_to0": 2089,
    "v27_within_plusminus5": 2535,
    "v33_preferred_minus5_to0": 2105,
    "v33_within_plusminus5": 2583,
    "v33_below_minus5": 496,
    "v33_above_plus5": 41,
    "v33_missing": 43,
}
METHODS = {
    "v27_coverage_stage_ft": "V27 Coverage",
    "v20_stage_bin_p75_all_stage_ft": "V20 stage-bin P75",
    "v31_upper_stage_ft": "V31 Upper (context)",
    "v33_consensus_stage_ft": "V33 frozen 75/25",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for block in iter(lambda: fh.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


def ensure_source(path: Path, source_policy: str) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Source ZIP not found: {path}. Place it in tmp_work/.")
    checksum = sha256_file(path)
    if source_policy == "frozen" and checksum != FROZEN_SHA256:
        raise ValueError(
            f"Frozen source SHA256 mismatch: {checksum}; expected {FROZEN_SHA256}. "
            "DO NOT switch to a different archive silently. For a deliberate "
            "future dataset, use --source-policy compatible and report it separately."
        )
    return checksum


def read_csv_gz(z: zipfile.ZipFile, member: str) -> pd.DataFrame:
    if member not in z.namelist():
        raise ValueError(f"Required ZIP member missing: {member}")
    with z.open(member) as raw:
        with gzip.GzipFile(fileobj=raw, mode="rb") as fd:
            return pd.read_csv(fd, dtype={"site_id": "string"}, low_memory=False)


def check_keys(frame: pd.DataFrame, label: str, *, allow_zero: bool = False):
    if not set(KEYS).issubset(frame.columns):
        raise ValueError(f"{label}: missing station keys {set(KEYS)-set(frame.columns)}")
    if frame.empty and not allow_zero:
        raise ValueError(f"{label}: no rows")
    if frame[KEYS].isna().any().any():
        raise ValueError(f"{label}: missing state or site_id")
    if not frame["site_id"].astype(str).str.fullmatch(r"\d{5,14}").all():
        raise ValueError(f"{label}: invalid USGS site_id format; preserve leading zeros")
    if frame.duplicated(KEYS).any():
        sample = frame.loc[frame.duplicated(KEYS, keep=False), KEYS].head(5)
        raise ValueError(f"{label}: duplicate station keys: {sample.to_dict('records')}")


def forbid_label_columns(frame: pd.DataFrame, label: str):
    unsafe = ("noaa", "action_stage", "signed_error", "reference_ft", "label_ft")
    bad = [c for c in frame.columns if any(s in c.lower() for s in unsafe)]
    if bad:
        raise ValueError(f"{label}: label leakage in reference-free input columns: {bad}")


def numeric_stage(frame: pd.DataFrame, column: str, label: str) -> pd.Series:
    if column not in frame.columns:
        raise ValueError(f"{label}: missing {column}")
    original = frame[column]
    values = pd.to_numeric(original, errors="coerce")
    if (original.notna() & values.isna()).any() or np.isinf(values.to_numpy(dtype=float)).any():
        raise ValueError(f"{label}: malformed stage values in {column}")
    return values.astype(float)


def stage_equal(a, b, tol=1e-10) -> np.ndarray:
    return np.isclose(np.asarray(a, float), np.asarray(b, float),
                      rtol=0, atol=tol, equal_nan=True)


def load_noaa_free_sources(source: Path, source_policy: str = "frozen") -> tuple[pd.DataFrame, dict]:
    """Pure prediction input. It does NOT open any EVALUATION_ONLY member."""
    checksum = ensure_source(source, source_policy)
    with zipfile.ZipFile(source, "r") as parent:
        base = read_csv_gz(parent, BASE_MEMBER)
        forbid_label_columns(base, "V31 baseline")
        check_keys(base, "V31 baseline")
        base["v27_coverage_stage_ft"] = numeric_stage(base, "v27_coverage_stage_ft", "V31 baseline")
        base["v31_upper_stage_ft"] = numeric_stage(base, "v31_upper_stage_ft", "V31 baseline")
        with zipfile.ZipFile(io.BytesIO(parent.read(NESTED_V27_MEMBER)), "r") as original:
            v27 = read_csv_gz(original, FROZEN_V27_MEMBER)
            forbid_label_columns(v27, "V27 original")
            check_keys(v27, "V27 original")
            v27["v27_coverage_stage_ft"] = numeric_stage(v27, "v27_coverage_stage_ft", "V27 original")
            v27 = v27[KEYS + ["v27_coverage_stage_ft", "v27_coverage_status"]]
        check = base[KEYS + ["v27_coverage_stage_ft"]].merge(
            v27[KEYS + ["v27_coverage_stage_ft"]], on=KEYS, how="outer",
            validate="one_to_one", indicator=True, suffixes=("_v31", "_v27")
        )
        if not check["_merge"].eq("both").all() or not stage_equal(
                check["v27_coverage_stage_ft_v31"], check["v27_coverage_stage_ft_v27"]).all():
            raise ValueError("V27 stage regression mismatch between frozen V27 and V31")
        with zipfile.ZipFile(io.BytesIO(parent.read(NESTED_ATLAS_MEMBER)), "r") as atlas:
            candidates = read_csv_gz(atlas, CANDIDATE_MEMBER)
            forbid_label_columns(candidates, "V31 multisignal atlas")
    p75 = candidates.loc[candidates["candidate_type"].eq(V20_TYPE)].copy()
    check_keys(p75, "V20 P75 atlas candidates")
    required = {"stage_ft", "reference_free", "basis", "support_note"}
    if not required.issubset(p75.columns):
        raise ValueError(f"V20 P75 candidates missing: {required-set(p75.columns)}")
    flag = p75["reference_free"].astype(str).str.lower()
    if not flag.eq("true").all():
        raise ValueError("V20 source does not declare all P75 candidates NOAA-free")
    if not p75["basis"].eq("reference_free_V20_discrete_stage_bin").all():
        raise ValueError("Unexpected V20 candidate construction or basis")
    p75["stage_ft"] = numeric_stage(p75, "stage_ft", "V20 P75 atlas candidates")
    if p75["stage_ft"].isna().any():
        raise ValueError("V20 P75 candidate rows contain missing stage values")
    if source_policy == "frozen":
        if len(base) != FROZEN_COUNTS["scheduled_stations"]:
            raise ValueError("Frozen V31 station inventory changed")
        if len(p75) != FROZEN_COUNTS["v20_p75_source_stations"]:
            raise ValueError("Frozen V20 P75 atlas candidate count changed")
    base = base[KEYS + ["v27_coverage_stage_ft", "v31_upper_stage_ft", "data_status"]]
    result = base.merge(
        p75[KEYS + ["stage_ft", "basis", "support_note"]].rename(columns={
            "stage_ft": "v20_stage_bin_p75_all_stage_ft",
            "basis": "v20_source_basis",
            "support_note": "v20_source_support_note"}),
        on=KEYS, how="left", validate="one_to_one", indicator=True
    )
    if result["_merge"].eq("right_only").any():
        raise ValueError("V20 source contains station absent from V27 population")
    result.drop(columns="_merge", inplace=True)
    result = result.merge(v27[KEYS + ["v27_coverage_status"]], on=KEYS,
                          how="left", validate="one_to_one")
    result = result.sort_values(KEYS, kind="stable").reset_index(drop=True)
    provenance = {
        "source_sha256": checksum, "source_policy": source_policy,
        "v27_national_stations": int(len(base)),
        "v20_p75_candidate_stations": int(len(p75)),
        "source_reference_free_members": [BASE_MEMBER, NESTED_V27_MEMBER,
                                          NESTED_ATLAS_MEMBER + "::" + CANDIDATE_MEMBER],
    }
    return result, provenance


def build_predictions(noaa_free: pd.DataFrame) -> pd.DataFrame:
    """Only source stages enter selection; no NOAA input or optimization."""
    d = noaa_free.copy()
    h0 = d["v27_coverage_stage_ft"].to_numpy(dtype=float)
    h1 = d["v20_stage_bin_p75_all_stage_ft"].to_numpy(dtype=float)
    joint = np.isfinite(h0) & np.isfinite(h1)
    d["v33_consensus_stage_ft"] = np.where(joint, W_V27 * h0 + W_V20 * h1, h0)
    d["v33_stage_status"] = np.select(
        [joint, np.isfinite(h0)],
        ["frozen_75_25_consensus", "v27_fallback_missing_v20"],
        default="abstain_missing_v27"
    )
    d["v20_available"] = np.isfinite(h1)
    d["v27_available"] = np.isfinite(h0)
    d["v20_minus_v27_ft"] = h1 - h0
    d["v33_minus_v27_ft"] = d["v33_consensus_stage_ft"] - h0
    d["method_rule"] = "0.75*V27+0.25*V20P75; V27 fallback if V20 missing"
    return d


def save_csv_gz(data: pd.DataFrame, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Deterministic gzip header permits archive hash comparison across reruns.
    with path.open("wb") as fileobj:
        with gzip.GzipFile(filename="", fileobj=fileobj, mode="wb", mtime=0, compresslevel=6) as gz:
            gz.write(data.to_csv(index=False, float_format="%.12g").encode("utf-8"))


def save_json(obj: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n")


def load_saved_csv_gz(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError("Predictions do not exist; run 'predict' first: " + str(path))
    return pd.read_csv(path, dtype={"site_id": "string"}, low_memory=False)


def predict(source: Path, output: Path, policy="frozen") -> dict:
    values, provenance = load_noaa_free_sources(source, policy)
    predictions = build_predictions(values)
    check_keys(predictions, "V33 predictions")
    forbid_label_columns(predictions, "V33 saved predictions")
    dest = output / "REFERENCE_FREE"
    save_csv_gz(predictions, dest / "01_station_candidates.csv.gz")
    counts = predictions.v33_stage_status.value_counts().to_dict()
    manifest = {
        "version": VERSION, "status": "REFERENCE_FREE_PREDICTION_COMPLETE",
        "source_sha256": provenance["source_sha256"],
        "source_policy": policy, "members_read": provenance["source_reference_free_members"],
        "noaa_used": False, "trained_model_used": False,
        "weights": {"V27_Coverage": W_V27, "V20_stage_bin_p75_all": W_V20},
        "candidate_type": V20_TYPE, "p75_definition":
            "75th percentile of unique supported 0.25-ft V20 stage bins over all derivative-quantile sources, precomputed by V31 atlas",
        "fallback": "Missing V20 -> unchanged V27; missing V27 -> abstain",
        "station_count": int(len(predictions)),
        "v20_source_stations": provenance["v20_p75_candidate_stations"],
        "decision_counts": {str(k): int(v) for k, v in counts.items()},
        "prediction_file_sha256": sha256_file(dest / "01_station_candidates.csv.gz"),
        "not_equivalent_to_observed_local_maximum": True,
        "exploratory_retrospective_rule_frozen_before_future_validation": True,
    }
    save_json(manifest, dest / "00_prediction_manifest.json")
    print("NOAA_FREE_PREDICTION_OK", manifest["station_count"], counts, flush=True)
    return manifest


def get_reference(source: Path, policy: str) -> pd.DataFrame:
    ensure_source(source, policy)
    with zipfile.ZipFile(source, "r") as z:
        r = read_csv_gz(z, EVAL_MEMBER)
    if not {"method", "reference_ft", "stage_ft", "signed_error_ft"}.issubset(r.columns):
        raise ValueError("Missing evaluation reference schema")
    # Audit consistency across source methods without using them in prediction.
    groups = r.groupby(KEYS, dropna=False)["reference_ft"].nunique(dropna=False)
    if groups.gt(1).any():
        raise ValueError("Conflicting NOAA references across frozen methods")
    baseline = r.loc[r.method.eq("v27_coverage_stage_ft")].copy()
    check_keys(baseline, "V31 frozen strict evaluation cohort")
    baseline["reference_ft"] = numeric_stage(baseline, "reference_ft", "reference evaluation")
    if baseline.reference_ft.isna().any():
        raise ValueError("Missing strict cohort reference value")
    baseline["stage_ft"] = numeric_stage(baseline, "stage_ft", "original V27 evaluation")
    baseline["signed_error_ft"] = numeric_stage(baseline, "signed_error_ft", "original V27 evaluation")
    return baseline


def evaluation_long(d: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for name in METHODS:
        block = d[KEYS + ["reference_ft", name]].copy()
        block.rename(columns={name: "stage_ft"}, inplace=True)
        block.insert(2, "method", name)
        block["signed_error_ft"] = block.stage_ft - block.reference_ft
        parts.append(block)
    return pd.concat(parts, ignore_index=True)


def classify_error(err):
    if pd.isna(err): return "missing"
    if err < -5: return "below_minus5"
    if err < 0: return "preferred_minus5_to_zero" # inclusive of -5
    if err == 0: return "exact_zero"
    if err <= 5: return "positive_zero_to_plus5"
    return "above_plus5"


def summarize_error(long: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for method, group in long.groupby("method", sort=False):
        e = group.signed_error_ft
        good = e.dropna()
        counts = pd.Series([classify_error(v) for v in e]).value_counts()
        row = {
            "method": method, "stations_scheduled": int(len(e)), "valid": int(len(good)),
            "missing": int(e.isna().sum()),
            "below_minus5": int(counts.get("below_minus5", 0)),
            "preferred_minus5_to_zero": int(counts.get("preferred_minus5_to_zero", 0)),
            "strictly_minus5_to_zero": int(((e > -5) & (e < 0)).sum()),
            "exact_minus5": int((e == -5).sum()),
            "exact_zero": int(counts.get("exact_zero", 0)),
            "positive_zero_to_plus5": int(counts.get("positive_zero_to_plus5", 0)),
            "above_plus5": int(counts.get("above_plus5", 0)),
            "within_plusminus5": int(((e >= -5) & (e <= 5)).sum()),
            "min_signed_error_ft": float(good.min()),
            "max_signed_error_ft": float(good.max()),
            "median_signed_error_ft": float(good.median()),
            "mean_signed_error_ft": float(good.mean()),
            "p05_signed_error_ft": float(good.quantile(.05)),
            "p25_signed_error_ft": float(good.quantile(.25)),
            "p75_signed_error_ft": float(good.quantile(.75)),
            "p95_signed_error_ft": float(good.quantile(.95)),
        }
        if sum(int(counts.get(k, 0)) for k in (
            "below_minus5", "preferred_minus5_to_zero", "exact_zero",
            "positive_zero_to_plus5", "above_plus5", "missing")) != len(e):
            raise AssertionError("Error categories are not an exhaustive partition")
        rows.append(row)
    return pd.DataFrame(rows)


def paired_audit(wide: pd.DataFrame) -> pd.DataFrame:
    a = wide["v27_coverage_stage_ft"] - wide["reference_ft"]
    b = wide["v33_consensus_stage_ft"] - wide["reference_ft"]
    e0 = a.notna() & a.between(-5, 5, inclusive="both")
    e1 = b.notna() & b.between(-5, 5, inclusive="both")
    p0 = a.notna() & a.ge(-5) & a.lt(0)
    p1 = b.notna() & b.ge(-5) & b.lt(0)
    result = wide[KEYS].copy()
    result["v27_error_ft"] = a
    result["v33_error_ft"] = b
    result["paired_valid"] = a.notna() & b.notna()
    result["v27_error_group"] = a.map(classify_error)
    result["v33_error_group"] = b.map(classify_error)
    result["within5_transition"] = np.select(
        [e0 & e1, ~e0 & e1, e0 & ~e1],
        ["both_within", "recovered_to_within", "regressed_to_outside"],
        default="both_outside_or_missing"
    )
    result["preferred_transition"] = np.select(
        [p0 & p1, ~p0 & p1, p0 & ~p1],
        ["both_preferred", "gained_preferred", "lost_preferred"],
        default="neither_preferred_or_missing"
    )
    return result


def histogram_1ft(long: pd.DataFrame) -> pd.DataFrame:
    e = long.signed_error_ft.dropna()
    lower = math.floor(float(e.min()))
    upper = math.ceil(float(e.max())) + 1
    bins = np.arange(lower, upper + 1, 1)
    result = []
    for method in METHODS:
        sub = long.loc[long.method.eq(method), "signed_error_ft"].dropna()
        counts, edges = np.histogram(sub, bins=bins)
        for i, n in enumerate(counts):
            result.append({"method": method, "bin_lower_ft_inclusive": edges[i],
                           "bin_upper_ft_exclusive": edges[i+1], "station_count": int(n)})
        if sum(counts) != len(sub): raise AssertionError("Histogram omitted observed errors")
    return pd.DataFrame(result)


def state_audit(wide: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for state, group in wide.groupby("state", sort=True):
        a = group.v27_coverage_stage_ft - group.reference_ft
        b = group.v33_consensus_stage_ft - group.reference_ft
        rows.append({"state": state, "stations": len(group),
            "v27_preferred": int(((a >= -5) & (a < 0)).sum()),
            "v33_preferred": int(((b >= -5) & (b < 0)).sum()),
            "v27_within5": int((a.abs() <= 5).sum()),
            "v33_within5": int((b.abs() <= 5).sum()),
            "v27_above5": int((a > 5).sum()), "v33_above5": int((b > 5).sum()),
            "v27_below5": int((a < -5).sum()), "v33_below5": int((b < -5).sum()),
            "v27_missing": int(a.isna().sum()), "v33_missing": int(b.isna().sum())})
    d = pd.DataFrame(rows)
    for m in ("preferred", "within5", "above5", "below5", "missing"):
        d[f"delta_{m}_count"] = d[f"v33_{m}"] - d[f"v27_{m}"]
    return d


def state_block_bootstrap(state: pd.DataFrame, reps: int=2000, seed: int=20261210) -> pd.DataFrame:
    """Descriptive geographic sensitivity. NOT an independent holdout test."""
    rng = np.random.default_rng(seed)
    m = len(state)
    if m < 2: return pd.DataFrame()
    idx = rng.integers(0, m, size=(reps, m))
    n = state.stations.to_numpy(dtype=float)[idx].sum(axis=1)
    rows = []
    for metric in ("preferred", "within5", "above5", "below5", "missing"):
        change = state[f"delta_{metric}_count"].to_numpy(dtype=float)[idx].sum(axis=1)
        pct = 100 * change / n
        rows.append({"metric": metric, "states": m, "iterations": reps,
            "resampling_unit": "state", "descriptive_not_prospective": True,
            "change_percentage_points_observed": float(100*state[f"delta_{metric}_count"].sum()/state.stations.sum()),
            "change_pp_p2_5": float(np.quantile(pct,.025)),
            "change_pp_p50": float(np.quantile(pct,.5)),
            "change_pp_p97_5": float(np.quantile(pct,.975))})
    return pd.DataFrame(rows)


def enforce_frozen_regression(summary: pd.DataFrame, frozen: bool):
    if not frozen: return
    src = summary.set_index("method")
    b = src.loc["v27_coverage_stage_ft"]
    f = src.loc["v33_consensus_stage_ft"]
    expectations = [
        (b, "stations_scheduled", "strict_cohort_stations"),
        (b, "valid", "v27_valid_in_strict_cohort"),
        (b, "preferred_minus5_to_zero", "v27_preferred_minus5_to0"),
        (b, "within_plusminus5", "v27_within_plusminus5"),
        (f, "preferred_minus5_to_zero", "v33_preferred_minus5_to0"),
        (f, "within_plusminus5", "v33_within_plusminus5"),
        (f, "below_minus5", "v33_below_minus5"),
        (f, "above_plus5", "v33_above_plus5"),
        (f, "missing", "v33_missing"),
    ]
    for obj, name, ref in expectations:
        actual, expected = int(obj[name]), FROZEN_COUNTS[ref]
        if actual != expected:
            raise ValueError(f"Frozen V33 regression mismatch: {name}: {actual} != {expected}")


def plot_evaluation(long: pd.DataFrame, summary: pd.DataFrame, output: Path):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    output.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(11.0, 5.8))
    names = ["v27_coverage_stage_ft", "v20_stage_bin_p75_all_stage_ft", "v33_consensus_stage_ft"]
    colors = ["#566C89", "#BE844B", "#147D83"]
    for name, col in zip(names, colors):
        vals = long.loc[long.method.eq(name), "signed_error_ft"].dropna()
        bins = np.arange(-28, 20, 1)
        cnt, edges = np.histogram(vals, bins=bins)
        ax.stairs(cnt, edges, label=f"{METHODS[name]} (n={len(vals):,})", linewidth=1.7, color=col)
    ax.axvspan(-5,0, color="#1E8F6A", alpha=.08, label="Preferred [−5,0) ft")
    for x in (-5,0,5):ax.axvline(x, color="#454545", linewidth=.8, linestyle="--", alpha=.7)
    ax.set_title("V33 frozen consensus | signed-error distributions")
    ax.set_xlabel("Predicted stage − NOAA Action Stage (ft)")
    ax.set_ylabel("Stations per 1-ft interval")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.legend(fontsize=9)
    ax.grid(axis="y", alpha=.15)
    fig.tight_layout()
    fig.savefig(output / "01_full_signed_error_histograms.png", dpi=180)
    plt.close(fig)

    cols=["below_minus5","preferred_minus5_to_zero","exact_zero","positive_zero_to_plus5","above_plus5","missing"]
    labels=["Below −5","Preferred [−5,0)","Exactly 0","(0,+5]","Above +5","Missing"]
    palette=["#9B5960","#1C827E","#74818B","#E4B66F","#BE7C4F","#A5A7A8"]
    order=["v27_coverage_stage_ft","v20_stage_bin_p75_all_stage_ft","v33_consensus_stage_ft"]
    data=summary.set_index("method").loc[order]
    fig,ax=plt.subplots(figsize=(11.0,5.5))
    bottom=np.zeros(len(order),dtype=int)
    for col,label,color in zip(cols,labels,palette):
        v=data[col].to_numpy(dtype=int)
        ax.bar(range(len(order)),v,bottom=bottom,label=label,color=color,width=.56)
        bottom += v
    ax.set_xticks(range(len(order)),[METHODS[k] for k in order])
    ax.set_ylabel("Scheduled strict-cohort stations")
    ax.set_title("V33 | complete error-category counts, including abstentions")
    ax.legend(loc="center left",bbox_to_anchor=(1.02,.5),fontsize=9)
    fig.tight_layout()
    fig.savefig(output / "02_error_category_counts.png", dpi=180)
    plt.close(fig)


def evaluate(source: Path, output: Path, policy="frozen", reps=2000) -> dict:
    checksum = ensure_source(source, policy)
    candidate_path = output / "REFERENCE_FREE" / "01_station_candidates.csv.gz"
    mpath = output / "REFERENCE_FREE" / "00_prediction_manifest.json"
    if not mpath.is_file(): raise ValueError("No completed NOAA-free prediction manifest")
    pm = json.loads(mpath.read_text())
    if pm.get("source_sha256") != checksum or pm.get("version") != VERSION:
        raise ValueError("Prediction provenance mismatch; rerun NOAA-free predict on this source first")
    if sha256_file(candidate_path) != pm.get("prediction_file_sha256"):
        raise ValueError("Saved predictions were changed after NOAA-free selection")
    candidates = load_saved_csv_gz(candidate_path)
    check_keys(candidates, "saved V33 predictions")
    forbid_label_columns(candidates, "saved V33 predictions")
    if not stage_equal(candidates.v33_consensus_stage_ft,
                       build_predictions(candidates).v33_consensus_stage_ft).all():
        raise ValueError("Saved V33 stage inconsistent with frozen formula")
    refs = get_reference(source, policy)
    if policy == "frozen" and len(refs) != FROZEN_COUNTS["strict_cohort_stations"]:
        raise ValueError("Frozen strict reference cohort station count changed")
    wide = refs[KEYS + ["reference_ft", "stage_ft", "signed_error_ft"]].rename(columns={
        "stage_ft": "original_v27_eval_stage_ft", "signed_error_ft": "original_v27_eval_error_ft"})
    wide = wide.merge(candidates[KEYS + list(METHODS.keys()) + ["v33_stage_status", "v33_minus_v27_ft"]],
                      on=KEYS,how="left",validate="one_to_one",indicator=True)
    if not wide._merge.eq("both").all():
        raise ValueError("Frozen reference cohort contains stations missing from predictions")
    if not stage_equal(wide.original_v27_eval_stage_ft, wide.v27_coverage_stage_ft).all():
        raise ValueError("Reference-only archived V27 stage disagrees with independent NOAA-free V27")
    if not stage_equal(wide.original_v27_eval_error_ft,
                       wide.v27_coverage_stage_ft - wide.reference_ft).all():
        raise ValueError("Original frozen signed V27 error does not reproduce")
    wide.drop(columns=["_merge"],inplace=True)
    long = evaluation_long(wide)
    summary = summarize_error(long)
    enforce_frozen_regression(summary, policy == "frozen")
    transitions = paired_audit(wide)
    states = state_audit(wide)
    bootstrap = state_block_bootstrap(states,reps=reps)
    hist = histogram_1ft(long)
    extremes = pd.concat([long.sort_values("signed_error_ft").groupby("method",sort=False).head(15),
                          long.sort_values("signed_error_ft").groupby("method",sort=False).tail(15)])
    dest=output / "EVALUATION_ONLY"
    save_csv_gz(long,dest/"01_strict_stationwise_signed_errors.csv.gz")
    save_csv_gz(wide,dest/"02_strict_stationwise_comparison.csv.gz")
    summary.to_csv(dest/"03_signed_error_summary.csv",index=False)
    hist.to_csv(dest/"04_full_signed_error_histogram_1ft.csv",index=False)
    transitions.to_csv(dest/"05_paired_transitions.csv",index=False)
    extremes.to_csv(dest/"06_extremes.csv",index=False)
    states.to_csv(dest/"07_by_state.csv",index=False)
    bootstrap.to_csv(dest/"08_state_block_bootstrap_DESCRIPTIVE.csv",index=False)
    plot_evaluation(long,summary,output/"FIGURES")
    manifest = {
        "version": VERSION, "status": "RETROSPECTIVE_EVALUATION_COMPLETE",
        "input_sha256": checksum, "cohort_source": EVAL_MEMBER,
        "strict_cohort_stations": int(len(refs)),
        "cohort_is_frozen_from_v31_not_independently_reverified": True,
        "authoritative_full_P00_and_datum_audit_recommended_before_production": True,
        "noaa_used_in_prediction": False, "noaa_used_in_evaluation": True,
        "parameters_unchanged_during_evaluation": True,
        "selection_is_retrospectively_chosen_and_needs_prospective_validation": True,
        "geographic_bootstrap_only_descriptive": True,
        "plot_histogram_shown_between_minus28_and_plus19_only_full_csv_preserves_extremes": True,
        "source_only_manifest_sha256": sha256_file(mpath),
        "full_signed_error_summary_sha256": sha256_file(dest/"03_signed_error_summary.csv"),
    }
    save_json(manifest,dest/"00_evaluation_manifest.json")
    print("EVALUATION_ONLY_OK", int(len(refs)), flush=True)
    print(summary[["method", "valid", "missing", "below_minus5", "preferred_minus5_to_zero",
                   "within_plusminus5", "above_plus5", "min_signed_error_ft",
                   "max_signed_error_ft"]].to_string(index=False), flush=True)
    return manifest


def verify(source: Path, output: Path, policy="frozen") -> None:
    checksum=ensure_source(source,policy)
    p=output/"REFERENCE_FREE"/"01_station_candidates.csv.gz"
    refman=output/"REFERENCE_FREE"/"00_prediction_manifest.json"
    evman=output/"EVALUATION_ONLY"/"00_evaluation_manifest.json"
    if not p.is_file() or not refman.exists() or not evman.exists():
        raise ValueError("Missing essential V33 generated artifacts")
    preds=load_saved_csv_gz(p)
    check_keys(preds,"V33 verification")
    forbid_label_columns(preds,"V33 verification")
    pm=json.loads(refman.read_text());em=json.loads(evman.read_text())
    if pm["source_sha256"]!=checksum or em["input_sha256"]!=checksum:
        raise ValueError("V33 source checksum mismatch in manifests")
    if pm["station_count"]!=len(preds): raise ValueError("Station counts inconsistent")
    if pm["prediction_file_sha256"]!=sha256_file(p):
        raise ValueError("Prediction payload checksum mismatch")
    f=output/"EVALUATION_ONLY"/"03_signed_error_summary.csv"
    if em["full_signed_error_summary_sha256"]!=sha256_file(f):
        raise ValueError("Evaluation summary checksum mismatch")
    s=pd.read_csv(f)
    if not s.stations_scheduled.eq(em["strict_cohort_stations"]).all():
        raise ValueError("Evaluation summary station denominator inconsistent")
    enforce_frozen_regression(s,policy=="frozen")
    print("V33_VERIFICATION_OK",len(preds),"station predictions,",em["strict_cohort_stations"],"evaluated stations")


def package(source: Path, output: Path, path: Path, policy="frozen") -> Path:
    verify(source,output,policy)
    path.parent.mkdir(parents=True,exist_ok=True)
    source_root=Path(__file__).resolve().parent.parent
    selected=[p for p in output.rglob("*") if p.is_file()]
    if not selected: raise ValueError("Nothing to package")
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for p in sorted(selected):
            z.write(p,arcname=p.relative_to(output).as_posix())
        for section in ("scripts","tests","docs"):
            folder=source_root/section
            for p in sorted(folder.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    z.write(p,arcname="SOURCE_CODE/"+p.relative_to(source_root).as_posix())
        r=source_root/"README_START_HERE.md"
        if r.exists():z.write(r,arcname="README_START_HERE.md")
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:raise ValueError("ZIP CRC verification failed")
    print("V33_NATIONAL_RESULTS_PACKAGED",path,"size",path.stat().st_size)
    return path


def main(argv=None):
    p=argparse.ArgumentParser(description="Frozen V33 conservative V27/V20 stage consensus")
    p.add_argument("action",choices=["predict","evaluate","verify","package"])
    p.add_argument("--source",type=Path,default=DEFAULT_SOURCE)
    p.add_argument("--output",type=Path,default=DEFAULT_OUTPUT)
    p.add_argument("--package",dest="package_file",type=Path,default=DEFAULT_PACKAGE)
    p.add_argument("--source-policy",choices=["frozen","compatible"],default="frozen")
    p.add_argument("--bootstrap-reps",type=int,default=2000)
    args=p.parse_args(argv)
    if args.bootstrap_reps < 50 or args.bootstrap_reps > 20000:
        p.error("--bootstrap-reps must be in [50, 20000]")
    if args.action=="predict":predict(args.source,args.output,args.source_policy)
    elif args.action=="evaluate":evaluate(args.source,args.output,args.source_policy,args.bootstrap_reps)
    elif args.action=="verify":verify(args.source,args.output,args.source_policy)
    elif args.action=="package":package(args.source,args.output,args.package_file,args.source_policy)

if __name__=="__main__":
    main()
