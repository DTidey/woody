# Conventional Commits and PR Title Check

**Spec file:** `docs/specs/19-conventional-commits-pr-title-check.md`
**Spec slug:** conventional-commits-pr-title-check
**Status:** Done
**Owner:** Claude
**Date:** 2026-12-01

## Problem statement
- The repository has no written rule for commit messages or PR titles.
- `main` uses squash merges, so the PR title becomes the commit subject on `main`.
- Recent commits on `main` already use the Conventional Commits format, but no check enforces it.

## Scope
In scope:
- Add the section `## Commit and PR Title Convention` to `AGENTS.md`, before `## PR Requirements`.
- Add one PR title line to `## PR Requirements` in `AGENTS.md`.
- Add the workflow `.github/workflows/pr-title-check.yml`.
- Add tests for the workflow, the title rule and the `AGENTS.md` section.
- Record the change in `CHANGELOG.md` under `## Unreleased`.

Out of scope / non-goals:
- Changes to the `CI`, `CodeQL`, auto-approve and Dependabot workflows.
- Changes to `.github/dependabot.yml`.
- A required status for `PR Title Check` in `## GitHub Enforcement`. The repository owner decides this in the GitHub ruleset.
- A local commit-message hook. The workflow checks PR titles only.
- Rewriting the history of earlier commits.
- A release.

## Assumptions
- The next available packet prefix is `19`. `18-candle-series-recent-window` uses `18`.
- The latest major tag of `amannn/action-semantic-pull-request` is `v6` (latest release `v6.1.4` on 2026-12-01).
- PyYAML is already pinned in `requirements.txt` and `requirements-dev.txt`. The tests use it and add no new dependency.
- Dependabot opens PRs as the user `dependabot[bot]`.

## Ambiguities surfaced
- The 72-character header limit is a documented rule. The workflow does not enforce it, because the action has no header length option. Reviewers check it by hand.
- The `BREAKING CHANGE:` footer is a documented rule. The workflow does not check it, because the action reads the PR title only.

## Proposed behavior / API
### Public interface
- Files/modules affected:
  - `AGENTS.md`
  - `.github/workflows/pr-title-check.yml`
  - `tests/test_pr_title_check.py`
  - `CHANGELOG.md`

### Inputs / outputs
- Inputs: `pull_request` events of the types `opened`, `edited`, `synchronize` and `reopened`.
- Outputs: the check `PR Title Check / Validate PR title` passes or fails on the PR title.
- Error handling: the action reports the failure reason on the check run. For a subject that starts with an uppercase letter, the error text is the value of `subjectPatternError`.

### Examples
- `feat: add x` passes.
- `fix(api): read Yahoo's data` passes.
- `feat!: drop py3.11` passes.
- `Feat: add x` fails, because the type is not in the list.
- `feat: Add x` fails, because the subject starts with an uppercase letter.
- `update readme` fails, because the title has no type.
- `feature: add x` fails, because the type is not in the list.
- `feat:add x` fails, because there is no space after the colon.

## Acceptance criteria
- AC1: `AGENTS.md` has the section `## Commit and PR Title Convention` before `## PR Requirements`. The section states these rules:
  - Every commit message and every PR title follows Conventional Commits 1.0.0: `<type>(<optional scope>): <subject>`.
  - The allowed types are `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore` and `revert`.
  - The subject uses the imperative mood and starts with a lowercase letter. It has no trailing period. The full header is 72 characters or fewer.
  - A breaking change uses `!` after the type or scope, plus a `BREAKING CHANGE:` footer.
  - An optional body after one blank line explains what changed and why.
  - Squash merges use the PR title as the commit subject on `main`. Thus the PR title must follow the same format.
  - Dependabot PRs are exempt from the title check. Dependabot titles start with `Bump`, in upper case.
- AC2: `## PR Requirements` in `AGENTS.md` contains the line "PR title follows the Commit and PR Title Convention (checked by `PR Title Check`)."
- AC3: `.github/workflows/pr-title-check.yml` has `name: "PR Title Check"` and the trigger `pull_request` with the types `opened`, `edited`, `synchronize` and `reopened`.
- AC4: The workflow has the top-level permissions `pull-requests: read` and no other permission. No step checks out or runs PR code.
- AC5: The workflow has one job `main`, named `Validate PR title`, with `runs-on: ubuntu-latest` and `if: github.event.pull_request.user.login != 'dependabot[bot]'`.
- AC6: The job step uses `amannn/action-semantic-pull-request@v6` with the env `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`. Its inputs are:
  - `types`: the 11 types from AC1.
  - `requireScope: false`.
  - `subjectPattern: ^(?![A-Z]).+$`.
  - `subjectPatternError`: a message that says the subject must not start with an uppercase letter.
- AC7: Tests in `tests/test_pr_title_check.py` load the workflow YAML and assert AC3 to AC6. The tests also apply the title rule with Python `re` to the eight titles in "Examples" and get the expected results.
- AC8: A test asserts that `AGENTS.md` contains the section from AC1 and lists the 11 types. `make lint`, `make test` and `make security` pass.

## Security considerations
- Auth/authz impact: The workflow uses `pull_request`. The token has `pull-requests: read` only. It cannot write to the repository or to the PR. For a PR from a fork, GitHub gives a read-only token and no secrets.
- Input handling or injection risk: The PR title is untrusted input. The action reads it from the event payload. No `run:` step interpolates the title into a shell. The workflow has no checkout step, so it never runs PR code.
- Secrets or credential handling: The workflow uses the scoped `secrets.GITHUB_TOKEN` only. It uses no other secret.
- Data exposure or privacy impact: None.
- File system access impact: None. The job does not check out the repository.
- Network or external service impact: The action calls the GitHub API to read the PR.
- Dependency or supply-chain impact: The workflow adds the third-party action `amannn/action-semantic-pull-request`, pinned to the major tag `v6`. Dependabot keeps GitHub Actions up to date. A compromised tag can change the action code, but the read-only token limits the effect.
- Security notes for reviewers/testers: Confirm that the workflow has no checkout step and no `run:` step, and that the permissions are `pull-requests: read` only.

## Edge cases
- A PR from `dependabot[bot]` skips the job. GitHub reports a skipped check.
- An edit of the PR title starts a new check run, because the trigger includes `edited`.
- A title with a scope and `!`, for example `feat(api)!: drop field`, passes.
- A title with an empty scope, for example `feat(): add x`, passes the action header format. Reviewers reject it by hand.

## Test guidance
- AC1 -> `tests/test_pr_title_check.py::test_agents_md_documents_commit_and_pr_title_convention`
- AC2 -> `tests/test_pr_title_check.py::test_agents_md_pr_requirements_reference_title_check`
- AC3 -> `tests/test_pr_title_check.py::test_workflow_name_and_trigger`
- AC4 -> `tests/test_pr_title_check.py::test_workflow_permissions_are_read_only_and_no_checkout`
- AC5 -> `tests/test_pr_title_check.py::test_workflow_job_skips_dependabot`
- AC6 -> `tests/test_pr_title_check.py::test_workflow_uses_semantic_pull_request_action`
- AC7 -> `tests/test_pr_title_check.py::test_title_rule` (parametrized) plus the AC3 to AC6 tests
- AC8 -> `tests/test_pr_title_check.py::test_agents_md_documents_commit_and_pr_title_convention`, `make lint`, `make test`, `make security`

## Decision log
- 2026-12-01: We use `pull_request`, not `pull_request_target`. Reasons:
  - From 2026-12-02, GitHub blocks `pull_request_target` by default in public repositories.
  - `pull_request` does not give the base repository context to PR code.
  - The check reads only the PR title.
  - The check also runs on the PR that adds the workflow.
- 2026-12-01: We pin the action to `v6`, the latest major tag. The existing tests accept any major version of an action, so Dependabot bumps do not break them.
- 2026-12-01: The `PR Title Check` status is not a required check. The repository owner decides this in the GitHub ruleset.
