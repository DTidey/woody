# Test Plan: sqlalchemy-2110-bump

Path: `docs/test-plans/23-sqlalchemy-2110-bump.md`
Spec: `docs/specs/23-sqlalchemy-2110-bump.md`

## What changed
- `requirements.txt` pins `sqlalchemy==2.1.10`. The previous pin was `2.1.9`.
- `requirements-dev.txt` pins `sqlalchemy==2.1.10`. The previous pin was `2.1.9`.
- No other pin changes. `requirements-dev.txt` keeps `filelock==4.3.0`.

## Acceptance criteria coverage
- AC1: `grep -n '^sqlalchemy==' requirements.txt requirements-dev.txt` shows `sqlalchemy==2.1.10` in both files.
- AC2: `git diff origin/main -- requirements.txt requirements-dev.txt` shows two removed lines, `sqlalchemy==2.1.9`, and two added lines, `sqlalchemy==2.1.10`. `grep -n '^filelock==' requirements-dev.txt` shows `filelock==4.3.0`.
- AC3: The pin lines of `git diff origin/main` are equal to the pin lines of the PR #124 diff. A `diff` of the two line sets shows no difference.
- AC4: `make security` reports `No known vulnerabilities found`. `git diff origin/main -- Makefile` is empty.
- AC5: `make lint` and `make test` pass.

## Validation environment
- We did not use the shared `.venv`. We made a new virtual environment in `/tmp`.
- We installed `requirements.txt` and `requirements-dev.txt` into it. `pip show` reports `SQLAlchemy 2.1.10` and `filelock 4.3.0`.
- We ran the commands of `make lint`, `make test` and `make security` against this virtual environment.
- The virtual environment is outside the repository. It is not part of this change.

## Results
- `ruff check .`: all checks passed.
- `ruff format --check .`: 118 files already formatted.
- `PYTHONPATH=backend pytest`: 127 passed, 1 warning. The warning is an existing Starlette deprecation warning about `httpx`.
- `bandit -q -r backend/app .github/scripts`: no findings.
- `pip-audit` with the Makefile arguments: `No known vulnerabilities found`.

## Edge cases
- From spec:
  - The `# via` comments under `sqlalchemy` did not change.
  - This packet does not depend on a later Dependabot action on PR #124.

## Notes
- Flaky risks: `pip-audit` reads a live vulnerability database. A new advisory for any pinned package can make `make security` fail later.
- Determinism considerations: The lockfile change is deterministic. No test needs the network, except `pip-audit`.
