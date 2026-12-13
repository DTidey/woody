# SQLAlchemy 2.1.10 Bump

**Spec file:** `docs/specs/23-sqlalchemy-2110-bump.md`
**Spec slug:** sqlalchemy-2110-bump
**Status:** Done
**Owner:** Claude
**Date:** 2026-12-13

## Problem statement
- Dependabot PR #124 bumps `sqlalchemy` from `2.1.9` to `2.1.10`.
- PR #124 is stale. Its base is older than the `filelock 4.3.0` re-pin from packet 22.
- On that old base, `make security` failed because of the `filelock==4.2.4` CVEs.
- Dependabot did not rebase or recreate PR #124 after the re-pin landed on `main`.
- This packet applies the same two pin changes on the current `main`.

## Scope
In scope:
- Change `sqlalchemy==2.1.9` to `sqlalchemy==2.1.10` in `requirements.txt`.
- Change `sqlalchemy==2.1.9` to `sqlalchemy==2.1.10` in `requirements-dev.txt`.
- Keep every other pin unchanged, including `filelock==4.3.0`.

Out of scope / non-goals:
- An upgrade of any other dependency.
- Changes to `.github/scripts/validate_pr.py`, the CI workflows, the Makefile or the application code.
- Changes to the runtime deployment.
- An `--ignore-vuln` exclusion.
- A change to PR #124.
- A `CHANGELOG.md` entry. Routine Dependabot bumps on `main`, for example #125 and #126, do not add one.
- A release.

## Assumptions
- The next available packet prefix is `23`. `22-filelock-cve-repin` uses `22`.
- `sqlalchemy 2.1.10` is a patch release. It needs no new sub-dependencies, because PR #124 changed only the `sqlalchemy` lines.

## Ambiguities surfaced
- None.

## Proposed behavior / API
### Public interface
- Files affected:
  - `requirements.txt`
  - `requirements-dev.txt`

### Inputs / outputs
- Inputs: The pin changes from PR #124.
- Outputs: Both lockfiles pin `sqlalchemy==2.1.10`. No other pin changes.
- Error handling: Not applicable.

### Examples
```text
$ grep -n '^sqlalchemy==' requirements.txt requirements-dev.txt
requirements.txt:52:sqlalchemy==2.1.10
requirements-dev.txt:165:sqlalchemy==2.1.10
```

## Acceptance criteria
- AC1: `requirements.txt` and `requirements-dev.txt` pin `sqlalchemy==2.1.10`.
- AC2: The lockfile diff against `main` changes only the two `sqlalchemy` lines. `requirements-dev.txt` keeps `filelock==4.3.0`.
- AC3: The lockfile pin changes are the same as the pin changes in PR #124.
- AC4: `make security` reports no known vulnerabilities. The Makefile `--ignore-vuln` list does not change.
- AC5: `make lint` and `make test` pass with the updated lockfiles installed.

## Security considerations
- Auth/authz impact: None.
- Input handling or injection risk: None.
- Secrets or credential handling: None.
- Data exposure or privacy impact: None.
- File system access impact: None.
- Network or external service impact: None.
- Dependency or supply-chain impact: Low. The change moves a runtime dependency by one patch version. `pip-audit` reports no known vulnerabilities for the new lockfiles.
- Security notes for reviewers/testers:
  - Confirm that the Makefile `--ignore-vuln` list does not change.
  - Confirm that `git diff` of the lockfiles touches only the `sqlalchemy` lines.

## Edge cases
- The `# via` comments under `sqlalchemy` must stay unchanged.
- A later Dependabot run can rebase or close PR #124. This packet does not depend on that result.

## Test guidance
- AC1 -> `grep -n '^sqlalchemy==' requirements.txt requirements-dev.txt`
- AC2 -> `git diff origin/main -- requirements.txt requirements-dev.txt` and `grep -n '^filelock==' requirements-dev.txt`
- AC3 -> Compare the pin lines of `git diff origin/main` with the pin lines of the PR #124 diff.
- AC4 -> `make security`
- AC5 -> `make lint`, `make test`

## Decision log
- 2026-12-13: We replace PR #124 with a packet on the current `main`. PR #124 did not rebase after the `filelock` re-pin.
- 2026-12-13: We copy the pin changes from PR #124 and do not run `pip-compile`. This keeps the change equal to the reviewed Dependabot change.
