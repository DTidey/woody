## PR title
- `build(deps): bump sqlalchemy to 2.1.10`

## Summary
- Bump `sqlalchemy` from `2.1.9` to `2.1.10` in `requirements.txt` and `requirements-dev.txt`.
- The pin changes are the same as the pin changes in Dependabot PR #124.
- PR #124 is stale. Its base is older than the `filelock 4.3.0` re-pin from packet 22.
- On that old base, `make security` failed because of the `filelock==4.2.4` CVEs.
- Dependabot did not rebase or recreate PR #124. This PR applies the same change on the current `main`.
- No other pin changes. `requirements-dev.txt` keeps `filelock==4.3.0`.

## Spec
- Spec: `docs/specs/23-sqlalchemy-2110-bump.md`
- Test plan: `docs/test-plans/23-sqlalchemy-2110-bump.md`
- PR draft path: `.ai/pr-description/23-sqlalchemy-2110-bump.md`

## Acceptance criteria
- [x] AC1: `requirements.txt` and `requirements-dev.txt` pin `sqlalchemy==2.1.10`.
- [x] AC2: The lockfile diff against `main` changes only the two `sqlalchemy` lines. `requirements-dev.txt` keeps `filelock==4.3.0`.
- [x] AC3: The lockfile pin changes are the same as the pin changes in PR #124.
- [x] AC4: `make security` reports no known vulnerabilities. The Makefile `--ignore-vuln` list does not change.
- [x] AC5: `make lint` and `make test` pass with the updated lockfiles installed.

## Security review
- [x] Security considerations were reviewed and updated in the linked spec
- [ ] No meaningful security impact
- [ ] Auth/authz behavior changed
- [ ] Secrets or credential handling changed
- [x] Input validation, data exposure, file access, network access, or dependencies changed
- Reviewer focus:
  - The change moves the runtime dependency `sqlalchemy` by one patch version.
  - `pip-audit` reports no known vulnerabilities for the new lockfiles.
  - Confirm that the lockfile diff touches only the `sqlalchemy` lines.

## Validation
- [x] `make lint`
- [x] `make test`
- [x] `make security`
- Additional commands:
  - We ran the commands in a new virtual environment in `/tmp`, not in the shared `.venv`.
  - `ruff check .` and `ruff format --check .` pass.
  - `pytest`: 127 passed.
  - `bandit`: no findings.
  - `pip-audit`: `No known vulnerabilities found`.

## GitHub checks
- Required checks for `main`:
  - `CI / test`
  - `CodeQL / analyze`

## Changelog
- [ ] Not added to `CHANGELOG.md`. Routine Dependabot bumps on `main`, for example #125 and #126, do not add an entry.

## Open Risks
- None known. `pip-audit` reads a live database, so a new advisory can make `make security` fail later.
- PR #124 stays open. A maintainer must close it after this PR merges.
