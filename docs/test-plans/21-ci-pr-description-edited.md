# Test Plan: ci-pr-description-edited

Path: `docs/test-plans/21-ci-pr-description-edited.md`
Spec: `docs/specs/21-ci-pr-description-edited.md`

## What changed
- `.github/workflows/ci.yml` triggers on `pull_request` with the types `opened`, `edited`, `synchronize` and `reopened`.
- The new file `tests/test_ci_workflow.py` covers the CI triggers, the `test` job and the validate step. It has 17 tests, including parametrized cases.

## Acceptance criteria coverage
- AC1: `test_ci_triggers_are_exact` asserts the exact `pull_request` types and the `push` branches. It also asserts that the raw file does not contain `pull_request_target`.
- AC2: `test_ci_required_check_runs_pr_validator` asserts these items:
  - The workflow name `CI` and the single job `test`.
  - No job-level `if:`.
  - The validate step, its `if:` and its `run:` command.
- AC3: the adversarial tests below.
- AC4: Run `make lint`, `make test`, `make security` and `validate_pr.py` with a local event payload.

## Adversarial cases
Each case first asserts that the real workflow has no problems. Then it asserts that the mutated copy has exactly the problem below.

| Case | Mutation | Problem |
| --- | --- | --- |
| edited-missing | `edited` removed from the types | trigger |
| synchronize-missing | `synchronize` removed from the types | trigger |
| types-removed-defaults-apply | `pull_request: null`, so the default types apply | trigger |
| types-key-dropped | `pull_request: {}` | trigger |
| extra-type-added | `labeled` added to the types | trigger |
| pull-request-target | `pull_request` replaced by `pull_request_target` | trigger |
| push-branches-widened | `push` branches `[main, develop]` | trigger |
| push-removed | `push` trigger removed | trigger |
| job-renamed | job `test` renamed to `build` | jobs |
| job-skipped-on-edited | job `if: github.event.action != 'edited'` | job if |
| validate-step-removed | validate step removed | validate step |
| validate-step-skipped-on-edited | validate step skips `edited` | validate step |

`test_adversarial_default_types_file_is_detected` writes a temporary `ci.yml` with no `types`. It uses 3 forms of `on`:
- the string `pull_request`
- the list `[pull_request, push]`
- a map with `pull_request: null`

## Mutation check against the workflow file
- We changed the real `ci.yml` 5 times, and restored it after each run. Then we ran `tests/test_ci_workflow.py`.
- On the real file, all 17 tests pass.
- The table below lists the failing regular tests for each mutation. The adversarial tests also fail, because they first assert that the real file has no problems.

| Mutation of `ci.yml` | Failing regular tests |
| --- | --- |
| `edited` removed from the types | `test_ci_triggers_are_exact`, `test_ci_required_check_runs_pr_validator` |
| `types` line removed | `test_ci_triggers_are_exact`, `test_ci_required_check_runs_pr_validator` |
| `pull_request` changed to `pull_request_target` | `test_ci_triggers_are_exact`, `test_ci_required_check_runs_pr_validator` |
| job `if:` that skips `edited` | `test_ci_required_check_runs_pr_validator` |
| `push` branches `[main, develop]` | `test_ci_triggers_are_exact`, `test_ci_required_check_runs_pr_validator` |

## PR validator check
- We ran `validate_pr.py` with a local event payload. The payload body is the PR draft of this packet. The base is `main` and the head is the packet commit.
- With all acceptance criteria ticked, the script passes.
- With AC2 unticked, the script fails. It reports that the PR body must check AC2.

## Edge cases
- From spec:
  - A title edit and a base branch change also start CI. GitHub controls this, so no repository test covers it.
  - A PR with a merge conflict does not start CI. GitHub controls this.
- Manual check: after merge, untick one acceptance criterion in an open PR. Confirm that `CI / test` runs again and fails. Tick it again and confirm that `CI / test` passes.

## Notes
- Flaky risks: None.
- Determinism considerations: The tests read repository files and temporary files only. They use no network.
