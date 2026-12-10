# Changelog

This file records intentionally published project milestones.

Release policy:
- Development packet numbers like `09-release-changelog-policy` are not release numbers.
- Release versions use `MAJOR.MINOR.PATCH` formatting such as `0.1.0`.
- A new release section is created only when explicitly requested.
- Changes can accumulate under `Unreleased` until a release is intentionally cut.

## Unreleased

### Added
- Added a changelog and documented the explicit-release workflow.
- Adopted Conventional Commits 1.0.0 for commit messages and PR titles. The new `PR Title Check` workflow checks PR titles and skips Dependabot PRs.

### Changed
- The auto-approve workflow now also approves repository-owner PRs from `hermes/` branches, alongside `codex/`.
- The auto-approve and Dependabot auto-manage workflows now run on `pull_request`, not `pull_request_target`. From 2026-12-02, GitHub blocks `pull_request_target` by default in public repositories.
- CI now runs again when a PR title, description or base branch is edited. Thus the PR description check in `CI / test` shows the current result.

### Fixed
- `GET /api/candles/series` no longer times out on the production TimescaleDB hypertable: it lists series with candles in the last 7 days and caches the result in-process for 10 minutes. Series with no candles in that window are no longer listed.

### Security
- Refreshed Python lockfiles to clear known vulnerabilities in transitive dependencies and enabled the `main` branch ruleset so failing checks block merges.
- Bumped transitive dependency `opentelemetry-api` from `1.45.1` to `1.45.2` to fix `CVE-2026-126360`.
- Bumped transitive dev dependency `filelock` from `4.2.4` to `4.3.0` to fix `CVE-2026-144333` to `CVE-2026-144405`.
