## Summary
- Adopt Conventional Commits 1.0.0 for commit messages and PR titles.
- Add the section `## Commit and PR Title Convention` to `AGENTS.md`, and a PR title line to `## PR Requirements`.
- Add the workflow `PR Title Check`. It checks the PR title with `amannn/action-semantic-pull-request@v6`.
- The workflow skips Dependabot PRs. It has `pull-requests: read` only and no checkout step.
- `PR Title Check` is not a required status. The repository owner decides this in the GitHub ruleset.

## Spec
- Spec: `docs/specs/19-conventional-commits-pr-title-check.md`
- Test plan: `docs/test-plans/19-conventional-commits-pr-title-check.md`
- PR draft path: `.ai/pr-description/19-conventional-commits-pr-title-check.md`

## Acceptance criteria
- [x] AC1: `AGENTS.md` has the section `## Commit and PR Title Convention` before `## PR Requirements`. The section states these rules:
  - The format and the 11 types.
  - The subject rules and breaking changes.
  - The body, squash merges and the Dependabot exemption.
- [x] AC2: `## PR Requirements` in `AGENTS.md` contains the line "PR title follows the Commit and PR Title Convention (checked by `PR Title Check`)."
- [x] AC3: `.github/workflows/pr-title-check.yml` has `name: "PR Title Check"` and the trigger `pull_request` with the types `opened`, `edited`, `synchronize` and `reopened`.
- [x] AC4: The workflow has the top-level permissions `pull-requests: read` and no other permission. No step checks out or runs PR code.
- [x] AC5: The workflow has one job `main`, named `Validate PR title`, with `runs-on: ubuntu-latest` and the Dependabot `if`.
- [x] AC6: The job step uses `amannn/action-semantic-pull-request@v6` with `GITHUB_TOKEN`, the 11 types, `requireScope: false`, `subjectPattern: ^(?![A-Z]).+$` and a `subjectPatternError`.
- [x] AC7: Tests in `tests/test_pr_title_check.py` load the workflow YAML, assert AC3 to AC6 and apply the title rule to the example titles.
- [x] AC8: A test asserts the `AGENTS.md` section and the 11 types. `make lint`, `make test` and `make security` pass.

## Security review
- [x] Security considerations were reviewed and updated in the linked spec
- [ ] No meaningful security impact
- [ ] Auth/authz behavior changed
- [ ] Secrets or credential handling changed
- [x] Input validation, data exposure, file access, network access, or dependencies changed
- Reviewer focus:
  - The workflow uses `pull_request`. Confirm that it has no checkout step and no `run:` step.
  - Confirm that the permissions are `pull-requests: read` only.
  - The workflow adds the third-party action `amannn/action-semantic-pull-request`, pinned to the major tag `v6`.

## Validation
- [x] `make lint`
- [x] `make test`
- [x] `make security`

## GitHub checks
- Required checks for `main`:
  - `CI / test`
  - `CodeQL / analyze`
- New check, not required: `PR Title Check / Validate PR title`.

## Changelog
- [x] Added to `CHANGELOG.md` under `## Unreleased`, to call out this change before the next explicit release.

## Open Risks
- The workflow does not enforce the 72-character header limit or the `BREAKING CHANGE:` footer. Reviewers check them by hand.
- The workflow uses the workflow file from the PR branch. Thus a PR can change or remove the check. Reviewers must check changes to `.github/workflows/pr-title-check.yml`.
- The action is pinned to a major tag, not to a commit SHA. A compromised tag can change the action code. The read-only token limits the effect.
