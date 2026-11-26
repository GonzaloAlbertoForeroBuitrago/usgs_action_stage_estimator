# Development workflow

Keep infrastructure, refactoring, and scientific changes in separate reviewable
commits. The published `v0.2.0` tag remains the original release, not a moving
pointer to `main`.

## Workspace

- `src/usgs_action_stage_estimator/`: installed package code.
- `scripts/`: reviewed repository runners and regression tools.
- `tests/`: automated tests.
- `docs/`: methods, results, execution and release documentation.
- `tmp_work/`: disposable helpers, downloads and review outputs; locally ignored.
- External `archive/usgs_action_stage_estimator/`: durable validation/provenance.
- External `outputs/`: research data, station outputs and frozen experiments.

Archive evidence and record the associated commit before deleting temporary
material. Do not put tokens, raw national caches or local working paths into a
release. The intentional reference data already shipped with the package is not
a temporary cache.

## Local checks

Use the existing Python 3.11 environment and the reviewed Ruff version:

```bash
python -m pip install -e '.[dev]' 'ruff==0.17.6'
python -m ruff format --check src scripts tests
python -m ruff check src scripts tests
python -m pytest -q tests/
git diff --check
```

At baseline commit `3c80256`, the local suite contains 142 tests. Four parametrized
historical E03 tests in `tests/test_e03_regression.py` require the owner's local
E03-E parquet products. They deliberately fail if those products are missing.
Do not fabricate or silently skip those fixtures in local release validation.

The public CI suite runs all other tests (138 cases at this baseline) using:

```bash
python -m pytest -q tests/ --ignore=tests/test_e03_regression.py
```

The explicit exclusion is an infrastructure/data boundary, not a passed
scientific regression. The national 3,717-station V15 comparison is a separate
local data-dependent procedure, not a GitHub CI step.

## Changes and review

Create a branch before editing. Prefer one purpose per branch. Check the staged
file list rather than staging the entire working directory indiscriminately.
Review important validation conditions instead of removing them merely to reduce
line count. Do not use blanket unsafe Ruff fixes.

For estimator changes, retain the V15 baseline, predeclare the experiment and
its output namespace, and preserve before/after station-level outputs and signed
error distributions. A refactor should reproduce the frozen method; a scientific
change should have an explicit new methodology identity. Previously inspected
validation outcomes must not later be called untouched validation.

For runner changes, test retry, missing-input, changed-input, corrupted-result,
and valid-no-estimate cases. Keep scientific computations separate from run-state
and resume decisions.

## CI versus release

`Quality checks` checks code and builds packages but never publishes them. Review
its first GitHub run before relying on it or making its job a required branch
check. A local helper pass is not evidence that GitHub Actions has run.

For GitHub/PyPI/Zenodo responsibilities, publishing permissions, citation metadata
and the release checklist, see
[`docs/DEVELOPMENT_RELEASE_POLICY.md`](docs/DEVELOPMENT_RELEASE_POLICY.md).
