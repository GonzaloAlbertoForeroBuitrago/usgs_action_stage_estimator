# Development versioning and branch discipline — after 0.3.1

**Status: proposed, incremental, reference-free scientific development; no release authorized by this document.**

## One work line and one stable line

- `main`: **stable, reviewed** software. Keep `pyproject.toml` at `0.3.1` until a reviewed update is deliberately merged. The published `usgs-action-stage-estimator==0.3.1` and detector `usgs-stage-peaks==0.3.1` are immutable historical releases.
- `research/post-031-chronological-evidence-20261213`: **the one active post-0.3.1 work line for now**. Use successive descriptive commits here rather than creating a branch for every scientific run. Keep Draft PR #1 open for review and integration, and update its evidence checklist. Do not merge while research-only API checks remain unverified.
- After this review has been accepted, prefer one consistently named long-lived `develop` branch for the next cycle; create it **only during coordinated branch cleanup**, to avoid accumulating overlapping branches. First audit all historical branch differences and unmerged commits. Never delete a historical branch solely from its name or age.
- `main` retains its existing CI and public Python API. Large station datasets, NOAA reference ledgers, workstation `tmp_work` archives and virtual environments stay outside Git.

## Distinguish three different things

1. **Research experiment identifier:** `RHTE-031-R2A`, `R2B`, `R2C`, `CHRONO-R1`. These name experiments and their checksum-sealed evidence, not package releases.
2. **Development software version:** a PEP 440 prerelease like `0.3.2.dev0`, then `0.3.2.dev1`, in `pyproject.toml` **only after** a reviewed, installable opt-in implementation has entered the package. These versions can be committed repeatedly to a single work branch; they are not published to PyPI by the ordinary PR quality workflow.
3. **Stable published package release:** `0.3.2`, promoted into `main` only after all release gates and an explicit publication decision. A Git commit or prerelease version number does **not** publish to PyPI, GitHub Releases or Zenodo.

The current GitHub workflow `.github/workflows/publish.yml` is triggered by a **published GitHub Release**, whereas `.github/workflows/quality.yml` runs on pushes and PRs and builds artifacts without uploading to PyPI. Therefore, do **not** publish a GitHub Release for a development commit.

## Exact development milestones

| Milestone | Git form | Publish? |
|---|---|---|
| Post-0.3.1 national results and 2019–2022 chrono evidence | Research commits and tests under `research/post_0_3_1/` | No |
| Optional, backward-compatible P80/cap4 stage API with native provenance | `0.3.2.dev0` if and only if installed-package integration is complete | No |
| Add time-stability quality grade, signed transition diagnostics, fail-closed interface | `0.3.2.dev1` and further dev commits if validated | No |
| National native parity + regression + no Action Stage leakage + independent scientific review | Freeze and document prerelease snapshot | No |
| Merge the approved branch into `main`, bump to stable `0.3.2`, tag/release after permission and checks | Stable `0.3.2` | Only by deliberate GitHub Release/PyPI/Zenodo action |

**Do not call a development version a new scientific validation.** Full-record H0 2,185 of 3,163 and chronological H0 2,075 of 3,163 use different historical scopes, and neither is untouched station-level validation. No stage computation is permitted to read Action Stage or past scored errors.

## Required quality / release checks

1. Source Parquet provenance and SHA-256: original `usgs-stage-peaks==0.3.1` data, timestamps, datum compatibility, event-row membership, UTC years and eligible >1-ft rises. Never rerun peak detection.
2. Reference-free candidate selection: action-stage columns rejected during inference; prohibit previous candidate heights, prior errors, and future event contamination.
3. Public estimator 0.3.1 behavior regression: existing imports, interfaces, default `OR_strict` and recurrent derivative interval behavior preserved.
4. Deterministic research module tests and year-split tests, including exact-1-ft thresholds, no-data outcomes, non-finite stages and leading-zero IDs.
5. All 3,163 comparable stations independently replayed where applicable; freeze predictions before scoring; complete 1-ft histogram, both tails, zero, extrema, 38/135 or other missing counts accurately reported according to the run.
6. `ruff format --check src scripts tests`, `ruff check src scripts tests`, complete portable `pytest`, a clean wheel/sdist build and `twine check`.
7. Confirm no secrets, source data, large ZIPs, research results labels or workstation-specific paths have entered the installable package.

## Project document

The authoritative user-facing complete post-0.3.1 research document lives in the ChatGPT Library folder `USGS_Action_Stage_Research` as Word and Markdown, and its concise fully web-readable Git counterpart is `docs/research/POST_0_3_1_FINDINGS_2026_12_13.md`. Prefer that Markdown GitHub document if a Word download fails. The research summary and complete historical chronology are review materials; they are not automatic package release notes.
