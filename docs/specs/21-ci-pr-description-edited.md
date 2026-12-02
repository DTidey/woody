# CI Re-runs When a PR Description Is Edited

**Spec file:** `docs/specs/21-ci-pr-description-edited.md`
**Spec slug:** ci-pr-description-edited
**Status:** Done
**Owner:** Claude
**Date:** 2026-12-02

## Problem statement
- `.github/workflows/ci.yml` triggers on `pull_request` with no `types` key. Thus only the default activity types start CI: `opened`, `synchronize` and `reopened`.
- The `test` job runs `.github/scripts/validate_pr.py`. This script reads the PR body. It checks the spec link and the ticked acceptance criteria.
- An edit of the PR body does not start CI. This causes two problems:
  - A green result stays green after a user unticks an acceptance criterion or breaks the spec link.
  - A red result stays red after a user fixes the PR body. The result changes only after the next push.

## Scope
In scope:
- Add `types: [opened, edited, synchronize, reopened]` to the `pull_request` trigger in `ci.yml`.
- Add a comment that explains `edited`.
- Add `tests/test_ci_workflow.py`.
- Record the change in `CHANGELOG.md` under `## Unreleased`.

Out of scope / non-goals:
- Other parts of `ci.yml`: the `push` trigger, the permissions, the job and the steps.
- Other workflows, `.github/dependabot.yml`, the ruleset and the required status checks.
- A `concurrency` group for CI runs.
- Changes to `validate_pr.py`.
- A release.

## Assumptions
- The next available packet prefix is `21`. `20-maintenance-workflows-pull-request` uses `20`.
- The required status checks stay `CI / test` and `CodeQL / analyze`.
- Only the repository owner edits PR descriptions. Thus body edits are rare, and each edit starts one CI run.

## GitHub documentation findings
We checked these facts on 2026-12-02.

1. Default activity types:
   - "By default, a workflow only runs when a `pull_request` event's activity type is `opened`, `synchronize`, or `reopened`."
   - Source: https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows#pull_request
   - `edited` is a valid activity type for `pull_request`. Source: the same page.
2. Scope of `edited`:
   - The webhook `edited` action covers 3 changes: an edit of the title, an edit of the body and a change of the base branch.
   - Source: https://docs.github.com/en/webhooks/webhook-events-and-payloads#pull_request
   - Thus a title edit also starts CI. A base branch change also starts CI.
3. Skipped jobs and required checks:
   - "A job that is skipped will report its status as "Success". It will not prevent a pull request from merging, even if it is a required check."
   - Source: https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/using-conditions-to-control-job-execution
4. Merge conflicts:
   - "Workflows will not run on `pull_request` activity if the pull request has a merge conflict."
   - Source: the events page in item 1.

## Design choice
We run the full `test` job on `edited`. We do not add a separate validate-only job. The reasons are these:
- `validate_pr.py` runs inside the required check `CI / test`. The PR body result must update this check.
- A separate job on `edited` gets a new check name, for example `CI / validate`. This name is not a required check. A new required check needs a ruleset change, which is out of scope.
- An `if:` that skips `test` on `edited` makes `CI / test` report "Success" (finding 3). This hides a broken PR body.
- The full job costs one complete CI run for each edit. This run includes the virtualenv, the dependency install, lint, security and tests. Body edits are rare in this repository, so we accept this cost.
- `validate_pr.py` and the job do not read the draft state. Thus we do not add `ready_for_review`.

## Ambiguities surfaced
- We did not measure the CI run time. Each edit starts one full run, so the cost scales with the number of edits.
- Several quick edits start several runs for the same head commit. The runs can possibly finish in a different order than the edits. We did not find GitHub documentation on which result the PR shows in that case. A `concurrency` group with `cancel-in-progress` removes this risk. It is out of scope, because it changes `ci.yml` beyond the trigger.
- A title edit also re-runs the full job. `validate_pr.py` does not read the title, so this run gives the same result. The separate `PR Title Check` workflow checks the title.

## Proposed behavior / API
### Public interface
- Files/modules affected:
  - `.github/workflows/ci.yml`
  - `tests/test_ci_workflow.py`
  - `CHANGELOG.md`

### Inputs / outputs
- Inputs: `pull_request` events of the types `opened`, `edited`, `synchronize` and `reopened`, and `push` events to `main`.
- Outputs: the same `CI / test` check as before. On a body edit, the check runs again against the new body.
- Error handling: unchanged. A failed step fails the job.

## Acceptance criteria
- AC1: `.github/workflows/ci.yml` triggers on exactly two events:
  - `pull_request` with the types `opened`, `edited`, `synchronize` and `reopened`, in this order and with no other keys.
  - `push` with `branches: [main]`.
- AC2: The required check `CI / test` runs `validate_pr.py` on every `pull_request` event, `edited` included. These items are true:
  - The workflow name is `CI` and the only job is `test`.
  - The `test` job has no `if:`.
  - The `Validate PR template and spec linkage` step runs `python .github/scripts/validate_pr.py` with `if: github.event_name == 'pull_request'`.
- AC3: `tests/test_ci_workflow.py` loads `ci.yml` with PyYAML and asserts AC1 and AC2. It has adversarial cases that mutate a copy of the loaded workflow or write a temporary workflow file. Each case must be reported as a problem. The cases include these mutations:
  - `edited` removed from the types.
  - `types` removed, so that the default types apply, in map, string and list form.
  - `pull_request` replaced by `pull_request_target`.
  - Wider or removed `push` branches.
  - A renamed job, a job-level `if:` that skips `edited`, and a removed or skipped validate step.
- AC4: `make lint`, `make test` and `make security` pass. `validate_pr.py` passes for the PR draft of this packet. It fails when one acceptance criterion in the PR body is unticked.

## Security considerations
- Auth/authz impact: None. The permissions stay `contents: read`. The trigger stays `pull_request`, so fork PRs get a read-only token as before.
- Input handling or injection risk: None. The PR body is already an input of `validate_pr.py`. The script reads it from the event file, not from a shell interpolation. The change only starts the same script more often.
- Secrets or credential handling: None. The workflow uses no secrets.
- Data exposure or privacy impact: None.
- File system access impact: None.
- Network or external service impact: More CI runs. Each edit starts one run. Each run downloads dependencies and calls `pip-audit`.
- Dependency or supply-chain impact: None.
- Security notes for reviewers/testers:
  - Confirm that the job has no `if:` that skips `edited`. A skipped required check reports "Success".
  - Confirm that the required check names do not change.

## Edge cases
- A user unticks an acceptance criterion: CI runs again and `CI / test` fails.
- A user fixes a broken PR body: CI runs again and `CI / test` can pass without a push.
- A user edits only the title: CI runs again and gives the same result.
- A user changes the base branch: CI runs again. `validate_pr.py` computes the changed files against the new base.
- A PR with a merge conflict: no workflow runs until the conflict is resolved.
- A push to `main`: CI runs as before. `validate_pr.py` does not run, because the step needs `github.event_name == 'pull_request'`.

## Test guidance
- AC1 -> `tests/test_ci_workflow.py::test_ci_triggers_are_exact`
- AC2 -> `tests/test_ci_workflow.py::test_ci_required_check_runs_pr_validator`
- AC3 -> `tests/test_ci_workflow.py::test_adversarial_ci_mutation_is_detected` (12 mutations), `test_adversarial_default_types_file_is_detected` (3 forms)
- AC4 -> `make lint`, `make test`, `make security`, and `python .github/scripts/validate_pr.py` with a local event payload

## Decision log
- 2026-12-02: We re-run the full `test` job on `edited`. A separate job needs a new required check name. A skipped `test` job reports "Success" and hides a broken PR body.
- 2026-12-02: We do not add `ready_for_review`. `validate_pr.py` and the job do not read the draft state.
- 2026-12-02: We do not add a `concurrency` group in this packet. The task allows only the trigger change in `ci.yml`.
