# USGS Action Stage Estimator

**Research software, not an operational flood warning.** Use the rising-limb workflow below for new analyses. It estimates a recurring gauge height at one station without training labels, Action Stage values, prior predictions, or a national list of stations. It cannot guarantee an estimate below a particular threshold.

## Start here

The estimator and `usgs-stage-peaks` are different distributions. Estimator 0.3.1 uses detector 0.3.1 outputs. The detector is unchanged. For a checkout of this source, install with `python -m pip install .` (Python 3.11 or higher).

```python
from pathlib import Path
from usgs_action_stage_estimator.rising_limbs import estimate_station

station = Path("outputs/national_stage_peaks_v031/TEXAS/08165500")
result, moments, derivatives = estimate_station(station)
print(result["site_id"], result["joint"])
print(result["rise_rate"], result["positive_acceleration"])
print(moments.head())
```

`estimate_station` reads one existing folder. It does not write to the source, run the detector again, download observations, or retrieve a threshold. Two input layouts are supported:

- National detector output: `processing_manifest.json`, the national processor's `source_provenance.json` identifying `usgs-stage-peaks` 0.3.1, `detected_events.parquet` and `filtered_stage.parquet`. A bare detector export without provenance does not meet this contract. Do not invent provenance.
- Previously audited limb inventory: `summary.json` with contract `p00-031-limbs-r1`, status PASS, detector provenance 0.3.1 and unchanged source hashes, plus `01_events.parquet` and `02_limb_links.parquet` matching the recorded SHA-256 values.

## What the code does

1. Keep usable rises strictly greater than 1 ft. Check the decimal boundary explicitly. Rank peak and paired rise independently within the station's eligible events. Retain an event if either average percentile rank is strictly above 0.75 (`OR_strict`). This is a proxy for substantial rises, not knowledge of a crossing.
2. Use original times from start through peak only. Reject invalid selected intervals, including gaps. Compute signed rise rates in ft/h and acceleration between rate midpoints in ft/h². Report count, mean, sample variance, skewness and excess kurtosis for stage, rate and acceleration by retained event. Undefined moments are missing. These moments are diagnostics, not weights.
3. Search from the median retained start to the median retained peak. For each event and signal, find the strongest positive value in range. Center a 1 ft neighborhood on its stage, constrained to the event. For the joint estimate, intersect rate and acceleration neighborhoods **within each event**. The maxima need not occur at the same time.
4. Count distinct events, then break ties by summed intensity rank and higher upper edge. Use the midpoint of the winning interval. A candidate needs at least two events. Distinct detected events do not prove independent storms. `estimate_ft` is `None` if evidence is insufficient. There is no fallback or threshold clipping.

## How to interpret the outputs

`result` is JSON-compatible. `moments` uses the original zero-based event row as index. `derivatives` preserves the event row, ending observation index, UTC midpoint times and the stage locations of each signed signal. The first interval of each rise has no acceleration. A rise rate is not streamflow velocity.

Only after saving predictions, evaluate against a compatible station reference using **estimate minus Action Stage** in feet. Report the entire histogram in 1 ft bins, missing estimates, extrema and both tails. The primary band is `[-5, 0)` ft. Never exclude a station based on its error.

## Development

`src/usgs_action_stage_estimator/rising_limbs.py` is the implementation for new work. Use `tests/test_rising_limbs.py` for its regression tests. The `research/` directory contains separate experiments; compatibility APIs are not part of this prediction path. Use `main` as the integration point. Do not commit station data or local work directories.

```bash
python -m pip install -e '.[dev]' 'ruff==0.17.6'
python -m ruff format --check src scripts tests
python -m ruff check src scripts tests
python -m pytest -q tests/ --ignore=tests/test_e03_regression.py
python -m build
python -m twine check dist/*
```

The portable suite excludes four local-data cases as in repository CI. See [the research record](https://github.com/GonzaloAlbertoForeroBuitrago/usgs_action_stage_estimator/blob/main/docs/BLIND_RISING_LIMBS.md) for the experiment, limitations and release checklist. License: Apache-2.0.


## Optional post-0.3.1 development strategy

On the development branch only, version 0.3.2.dev0 provides an explicitly
opt-in historical P80/cap4 midpoint and descriptive year-stability grade:

```python
from usgs_action_stage_estimator.experimental_stage import estimate_experimental_stage

result = estimate_experimental_stage(
    verified_original_event_frame,
    from_utc="2019-01-01T00:00:00Z",
    until_utc="2023-01-01T00:00:00Z",
)
```

This is not a change to the published OR_strict rising-limb estimator and
does not claim to identify bankfull or a guaranteed Action Stage. Read
[the opt-in preview contract](docs/research/POST_0_3_1_PREVIEW_API.md).
