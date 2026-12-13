"""Read-only native 0.3.1 source parity pilot for the opt-in 0.3.2.dev0 API.

Reuse the already checksum-verified native inventory and chronological reader.
Never read NOAA Action Stage, stage error columns or an earlier winner as inputs.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
import sys
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve()
SOURCE = SCRIPT.parents[1] / "src"
sys.path.insert(0, str(SOURCE))

from usgs_action_stage_estimator.experimental_stage import (  # noqa: E402
    estimate_experimental_stage,
)

EXPECTED_NATIVE = "155694564d3991b560df4599a794e27d470fc18f485c6d37b1cfb63f3931d858"
EXPECTED_CHRONO = "29d549ffab14eb6a52f36edd3bd7ca3f5c934ff13c7a78470bd98139ede06325"


def _sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _checked_module(path: Path, digest: str, name: str):
    if not path.is_file() or _sha(path.read_bytes()) != digest:
        raise RuntimeError(f"Missing or modified verified local module: {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot read original audit module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _close(actual, recorded, name: str, site: str) -> None:
    if recorded in ("", None):
        if actual is not None:
            raise AssertionError(f"{site} {name}: expected missing, found {actual}")
        return
    if actual is None or not math.isclose(
        float(actual), float(recorded), rel_tol=0, abs_tol=1e-9
    ):
        raise AssertionError(f"{site} {name}: got {actual}; sealed {recorded}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.limit <= 3163:
        raise ValueError("limit must be between 1 and 3163")
    root = args.root.expanduser().resolve(strict=True)
    review = args.review.expanduser().resolve(strict=True)
    if root.name != "usgs_mrms_research":
        raise ValueError("Unexpected source project root")
    work = root / "tmp_work"
    native = _checked_module(
        work / "RHTE031_NATIVE_GATE_R1/NATIVE_GATE.py",
        EXPECTED_NATIVE,
        "post031_original_native",
    )
    chrono = _checked_module(
        work / "RHTE031_CHRONO_R1/CHRONO_BLIND.py",
        EXPECTED_CHRONO,
        "post031_original_chrono",
    )
    e03, jobs = native.roster(root)
    if len(jobs) != 3163:
        raise RuntimeError("Frozen source cohort is not 3163 stations")
    blind = []

    for index, station, inventory in jobs[: args.limit]:
        site = f"{station[0]}/{station[1]}"
        report, summary = native.report_for(root, e03, station, inventory)
        source_path = report / "01_events.parquet"
        expected = summary["output_files"]["01_events.parquet"]
        if (
            not source_path.is_file()
            or source_path.is_symlink()
            or source_path.stat().st_size != expected["bytes"]
            or native.sha(source_path) != expected["sha256"]
        ):
            raise RuntimeError(f"Original source event Parquet changed: {site}")
        events, _storage = chrono.read_date_partition(source_path, "train")
        result = estimate_experimental_stage(
            events, from_utc="2019-01-01T00:00:00Z", until_utc="2023-01-01T00:00:00Z"
        )
        blind.append((index, station, result))
    # The new candidate and grade are computed before any prior stage is read.
    # Read only the two sealed BLIND archive members; do not scan scored files.
    with zipfile.ZipFile(review) as archive:
        seal = json.loads(archive.read("blind_seal.json"))
        saved = archive.read("train_blind_predictions.csv")
        if seal["station_count"] != 3163 or _sha(saved) != seal["train_blind_sha256"]:
            raise RuntimeError("Saved blind prediction seal mismatch")
        if seal["action_stage_used"] or seal["future_rows_used"]:
            raise RuntimeError("Original prediction seal is not reference-free")
        ledger = {}
        for record in csv.DictReader(io.StringIO(saved.decode("utf-8"))):
            key = record["state"], record["site_id"]
            if key in ledger:
                raise ValueError(f"Duplicate saved station {key}")
            ledger[key] = record
    if len(ledger) != 3163:
        raise RuntimeError("Saved blind cohort is not 3163 stations")
    for index, station, result in blind:
        site = f"{station[0]}/{station[1]}"
        recorded = ledger[station]
        if (
            result["status"] != recorded["status"]
            or result["grade"] != recorded["grade"]
        ):
            raise AssertionError(f"{site}: status or grade differs from seal")
        for current, historical in (
            ("eligible", "train_eligible"),
            ("p80_events", "train_p80"),
            ("capped_events", "train_capped"),
            ("years", "train_years"),
        ):
            if int(result[current]) != int(recorded[historical]):
                raise AssertionError(f"{site}: {current} differs from seal")
        for current, historical in (
            ("estimate_ft", "estimate_ft"),
            ("half_shift_ft", "early_late_shift_ft"),
            ("loyo_max_shift_ft", "loyo_max_shift_ft"),
            ("peak_spread_ft", "peak_spread_ft"),
        ):
            _close(result[current], recorded[historical], current, site)
        if index <= 5 or index % 100 == 0 or index == args.limit:
            print(
                f"[{index}/{args.limit}] PASS {site}: "
                f"stage={result['estimate_ft']}, grade={result['grade']}",
                flush=True,
            )
    print(
        f"PASS: {args.limit} native Parquet station records match the sealed "
        "2019–2022 blind H0 estimates and grades. Action Stage not opened."
    )


if __name__ == "__main__":
    main()
