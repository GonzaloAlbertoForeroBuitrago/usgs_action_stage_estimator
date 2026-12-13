# Post-0.3.1 version and branch workflow

**Current published baseline:** `usgs-action-stage-estimator==0.3.1` / `usgs-stage-peaks==0.3.1`.

## Purpose

Develop additive, **deterministic** hydrological stage estimators, derivative evidence, and temporal confidence grades without machine learning or reference-stage leakage. Preserve all public 0.3.1 entry points and behavior until reviewed.

## One active research branch, one integration branch

- `main`: reviewed, integration-ready source. Never force-push or merge failing CI. Having code on main is *not* equivalent to publishing PyPI.
- `research/post-031-chronological-evidence-20261213`: **the existing single active post-0.3.1 review/development branch**. Keep successive research milestones as ordinary reviewable commits here. Avoid creating a separate Git branch for H1, H2, R2-A, R2-B, R2-C, or each version experiment.
- Other pre-existing historical branches are left untouched pending a separate comparison. Do not delete unmerged branches without verifying unique work.
- Open one draft PR for the research milestone and review the diff, checks and scientific record before merging to main. Once merged, close and delete its disposable branch through GitHub when no unique work remains. A future stable long-lived `develop` branch can replace the research branch **after** that cleanup, but we will not add it now and increase branch clutter.

## Version numbering: development != publication

1. Commit and test individual post-0.3.1 research milestones without changing the distributed version from 0.3.1 while the code resides only in `research/`. Commit messages should describe scope, e.g. `research(post031): stage/year stability tests`.
2. When a **new optional installable feature** has an approved specification, create an implementation milestone based on `0.3.2.dev0` **on the development branch only**, and increment to `0.3.2.dev1` as appropriate. Do not upload `*.devN` to PyPI unless separately and explicitly approved. In particular, never republish test wheels marked 0.3.1: the public 0.3.1 release is immutable.
3. Require green formatting/lint, full portable tests, native provenance/Parquet replay, zero changes to old API defaults, and reviewed national signed-error distributions. Refuse Action Stage columns or prior winning heights in blind inference.
4. Merge the reviewed release candidate to `main`. Only after merge checks and local source tests pass, change the version to final `0.3.2` in the intended release commit, update the changelog and citation metadata, and create a matching tag and **GitHub Release**. Do not publish a GitHub Release for experiments.
5. Publishing is a **separate action**: the repository `.github/workflows/publish.yml` is triggered by `release: published` and may upload to PyPI. Verify PyPI and Zenodo separately, by exact version and digest. A commit, branch push, merge, tag or local build alone is not publication.

## What belongs where

| Location | Include | Exclude |
|---|---|---|
| `src/usgs_action_stage_estimator/` | Reviewed installable features; 0.3.1 public API compatibility | Unreviewed research scripts, labels |
| `research/post_0_3_1/` | P80/cap4 experimental estimators, year grade, provenance docs | Raw station series, private NOAA reference ledger |
| `tests/` | Deterministic regression, no-leakage, chronological controls | Tests dependent on hidden prior winners |
| `docs/research/` | Source-grounded results, full tails, negative findings, release criteria | Incorrect claims of ML, bankfull confirmation or independent validation |
| Local `~/Documents/usgs_mrms_research/tmp_work/` | Full national data, staged scripts, ZIPs, Parquet and sealed scoring exports | Commit to Git |

## Next decision

The national H0 P80/cap4 midpoint is a **post-0.3.1 research comparator** (2,185 / 3,163 in [-5, 0) on the development cohort), **not** the published 0.3.1 OR_strict method. R2-A/B/C variations did not outperform that H0 target count. The chronology test supports an optional descriptive year-stability grade, not a calibrated probability or bankfull proof. Until native tests, CI, and an independently planned evaluation justify an opt-in installable estimator, **do not promote a new default or claim 0.3.2 is published**.
