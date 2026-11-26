# Development, publication and research policy

This policy separates development checks from publication. It does not change
V15, the package version, existing tags, the publishing workflow, or DOI metadata.

## 1. Three independent responsibilities

| Surface | Responsibility | What does not imply success here |
| --- | --- | --- |
| GitHub `main` | Reviewed development code and automated checks | A green CI run is not a release or a new scientific result. |
| PyPI | Installable distributions for a named package version | A GitHub tag or Zenodo record does not prove the files reached PyPI. |
| Zenodo | Archived, citable version of a GitHub release when the integration is enabled | A successful archive does not prove the PyPI upload succeeded. |

At this organization's starting checkpoint, `v0.2.0` remains at `fe6a604`.
Development commit `5487278` contains the Ruff refactor, and `3c80256` contains
the runner resume-safety fix. The published version and the newer development
checkout are therefore deliberately distinct. Do not reinstall the public
0.2.0 wheel and assume it contains changes only present on `main`.

No new release is required merely to add the quality workflow.

## 2. Quality workflow: check, do not publish

`.github/workflows/quality.yml` runs for branch pushes, pull requests targeting
`main`, and manual dispatch. It does not run on tag-only pushes or releases.
It uses read-only repository permissions, no publishing environment, no custom
secrets, no OIDC write permission, and no upload or release commands.

The workflow uses Python 3.11 on Ubuntu 24.04 and Ruff 0.17.6. This initial scope
is not a claim that every OS/Python combination has been validated. Official
GitHub actions are referenced by reviewed major versions; these are not immutable
commit pins. Tool and dependency versions are printed to aid diagnosis.

Checks:

1. Ruff formatting without rewriting files and Ruff lint without automatic fixes.
2. All portable tests: 138 at the starting checkpoint.
3. Build a wheel and a source distribution, and run Twine's metadata check.
4. Check required code, packaged reference data, documentation and runners.
5. Reject accidental temporary outputs/caches in the distributions.
6. Install the wheel into a separate virtual environment, run `pip check`, and
   exercise public imports and the evaluation-only reference-scale diagnostic.
7. Confirm the imported package is in the wheel environment, not the source tree.
8. Confirm tracked files were not rewritten.

The artifacts are test builds and are never uploaded to PyPI. They are not
new releases even though their internal version remains the current metadata
version. Do not manually upload development builds carrying an already-published
version number.

### Local data-dependent tests remain mandatory

Four cases in `tests/test_e03_regression.py` require historical E03-E parquet
files in the owner's `Documents/usgs_mrms_research/outputs/...` tree. The original
file explicitly fails on missing fixtures. Its code is unchanged.

Public CI excludes that one file explicitly. The local helper runs the whole
suite, including those four cases (142 total at this checkpoint). Both counts
must be reported honestly; 138 CI passes are not 142 local passes.

The national V15 equivalence check is separate again. Its 3,717/3,717 baseline
result, related source commit, inputs and hashes belong in the external research
archive. Do not download private national inputs merely to make public CI green.

## 3. Existing PyPI publishing workflow

The reviewed `.github/workflows/publish.yml` uses `release: types: [published]`.
It builds and validates distributions, then publishes using the GitHub
`pypi` environment and PyPI Trusted Publishing. This organization patch leaves
that file byte-for-byte unchanged.

**Quality checks are not yet a hard dependency of that existing release job.**
The maintainer must require successful checks on the exact release commit before
publishing. Adding a quality workflow alone does not enforce branch protection
or block someone who manually publishes an unreviewed release.

Recommended repository rule after the first green GitHub run: require the
`Python 3.11 quality and package` check before merging to `main`, and use reviewed
pull requests. Do not bypass protected-branch failures by force-pushing.

### Trusted Publishing maintenance

The earlier 0.2.0 release was uploaded manually after `invalid-publisher`.
A later successful manual upload does not repair that configuration.
The account setting is not inspectable from this source bundle and is not
claimed to be fixed.

Expected intended publisher identity:

```text
PyPI project:  usgs-action-stage-estimator
GitHub owner:  GonzaloAlbertoForeroBuitrago
Repository:    usgs_action_stage_estimator
Workflow:      publish.yml
Environment:   pypi
```

Check those fields in the existing PyPI project's Manage > Publishing page and
confirm the GitHub environment settings before the next release. The environment
field is optional in PyPI generally; `pypi` is the intended project-specific
restriction here. Do not assume a blank field alone explains every failure.
Do not copy an unexpected OIDC identity into PyPI without checking it against
the intended repository. Do not put tokens into workflow/source files.

Do not rerun the old 0.2.0 upload job as a test: its files are already published.
A genuine future version or a separately configured TestPyPI project is needed
for a non-duplicating end-to-end publication check.

## 4. Zenodo and citations

Keep the existing GitHub-to-Zenodo integration and existing published record.
Do not mint a new DOI merely for this maintenance branch or overwrite the old
release tag. Zenodo's archive operation and PyPI upload are independent consumers
of a release; verify their success separately.

Before a future release, inspect the actual repository citation metadata and
Zenodo record. If `.zenodo.json` exists, Zenodo gives it precedence over
`CITATION.cff`; do not create a second, conflicting metadata source blindly.
Copy identifiers only from the verified record. Record the version DOI for the
specific archived release and distinguish it from the concept DOI covering
versions. No DOI is invented or edited by this patch.

The local installer inventories existing `CITATION.cff` and `.zenodo.json` if
present, but it does not query account settings, edit metadata or certify DOI
alignment. Missing metadata is a recorded follow-up, not a reason to invent it.

## 5. Future release checklist

Complete before creating a new version/tag:

- Reviewed source and docs on the intended release commit; clean working tree.
- Green quality check on that commit and the full local test suite.
- Required frozen regression/pilot evidence archived and linked to the commit.
- Consistent package version, changelog and release/citation metadata.
- Reviewed source/wheel contents and a clean installed-wheel check.
- Trusted Publisher identity and any deployment approval requirements reviewed.

Then create a new tag on the verified commit and a GitHub Release. Verify both
the exact-version PyPI API/artifacts/clean installation and the Zenodo version
record. Do not infer either from the other. Only after these checks may disposable
helpers be removed; retain compact evidence outside `tmp_work/` permanently.

For maintenance changes, choose an appropriate new package release separately;
for scientific method changes, also change the methodology identifier and record
the statistical comparison. Never move the published `v0.2.0` tag.

## 6. Return to scientific improvement

Once the infrastructure check is green, stop broad refactoring. Preserve V15 as
the benchmark and investigate one explicit hypothesis at a time on a research
branch/output namespace. Selection remains independent of NOAA Action Stage.

Report full coverage, signed-error histograms, minimum/maximum, count below -5,
count in [-5,0), exact-zero/nonnegative behavior and count above +5. Distinguish
failures outside the strict target from failures outside +/-5. Preserve missing
predictions and reference-compatibility flags separately; never clip predictions
or discard stations merely to meet a desired error band.

The 691 prospective outcomes have now been inspected. Further choices based on
those outcomes are development/calibration, not new untouched validation. A new
independent claim needs appropriate new evidence. A range-based reference-scale
flag is a diagnostic, not proof of a datum correction or permission to silently
remove large errors.

## Primary documentation consulted

- Ruff integration: https://docs.astral.sh/ruff/integrations/
- GitHub workflow syntax: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- GitHub release triggers: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#release
- PyPI publisher setup: https://docs.pypi.org/trusted-publishers/adding-a-publisher/
- PyPI troubleshooting: https://docs.pypi.org/trusted-publishers/troubleshooting/
- Zenodo GitHub releases: https://help.zenodo.org/docs/github/archive-software/github-upload/
- Zenodo citation metadata: https://help.zenodo.org/docs/github/describe-software/citation-file/
