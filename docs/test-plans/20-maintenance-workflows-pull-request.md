# Test Plan: maintenance-workflows-pull-request

Path: `docs/test-plans/20-maintenance-workflows-pull-request.md`
Spec: `docs/specs/20-maintenance-workflows-pull-request.md`

## What changed
- `.github/workflows/auto-approve-own-prs.yml` and `.github/workflows/auto-manage-dependabot-prs.yml` trigger on `pull_request`, not `pull_request_target`.
- Each workflow has a comment that forbids checkout steps and steps that run PR code.
- The new file `tests/test_maintenance_workflows.py` covers the two workflows, the Dependabot changed-files filter and all workflow triggers. It has 54 tests, including parametrized cases.
- `tests/test_security_workflow_docs.py` asserts `pull_request:` and the absence of `pull_request_target`.
- Packet 17 text records the trigger change.

## Acceptance criteria coverage
- AC1:
  - `test_auto_approve_trigger_and_permissions` asserts the name, the `pull_request` trigger with `branches: [main]` and the permissions.
  - `test_auto_approve_condition_steps_and_no_checkout` asserts the `if:`, the `Approve PR` step and the absence of checkout steps.
- AC2:
  - `test_dependabot_trigger_and_permissions` asserts the name, the trigger types, `branches: [main]` and the permissions.
  - `test_dependabot_conditions_steps_and_no_checkout` asserts the two `if:` conditions, `needs`, the steps, the filter and the absence of checkout steps.
  - The AC4 tests cover the changed-files filter.
- AC3: `test_no_workflow_uses_pull_request_target` parses every `.yml` and `.yaml` file in `.github/workflows/`. It also checks the raw text.
- AC4:
  - `test_dependabot_filter_allowlist_and_predicate_are_exact` asserts the exact set of 5 allowed root files, the exact `eligible` expression and the `eligible` output.
  - `test_dependabot_filter_decides_eligibility` runs the translated `eligible` expression on 21 file lists. The table below lists them.
- AC5: the adversarial tests below.
- AC6: `test_github_guardrails_files_exist_and_match_documented_checks` asserts `pull_request:` and no `pull_request_target`. Run `make lint`, `make test` and `make security`.

## How the filter tests work
- The test run has no Node, so the tests do not run the JS.
- `_extract_filter` reads the strings in `new Set([...])`. The Set body must contain only string literals.
- `_extract_filter` translates the `const eligible = ...;` expression into Python. It translates only these JS forms:
  - `files.length`
  - `files.every(({ filename }) => ...)` and `files.some(({ filename }) => ...)`
  - `allowedRootFiles.has(filename)`
  - `startsWith`, `endsWith`, `&&`, `||`, `!`, `true` and `false`
- An AST whitelist checks the Python expression before it runs. Other names, methods or syntax make the extraction fail. Then the test fails.

## File-list cases
| Case | Files | Eligible |
| --- | --- | --- |
| all allowed | `pyproject.toml`, `requirements.txt`, `requirements-dev.txt` | yes |
| root file (5 cases) | each allowed root file alone | yes |
| workflow .yml | `.github/workflows/ci.yml` | yes |
| workflow .yaml | `.github/workflows/ci.yaml` | yes |
| workflow and root file | `.github/workflows/ci.yml`, `requirements.in` | yes |
| empty | none | no |
| one forbidden | `backend/app/main.py` | no |
| mixed allowed and forbidden | `requirements.txt`, `backend/app/main.py` | no |
| mixed forbidden first | `frontend/src/main.ts`, `requirements.txt` | no |
| non-YAML under workflows | `.github/workflows/run.sh` | no |
| YAML suffix not at end | `.github/workflows/ci.yml.bak` | no |
| nested workflows dir | `backend/.github/workflows/ci.yml` | no |
| workflows prefix lookalike | `.github/workflowsx/ci.yml` | no |
| other .github file | `.github/dependabot.yml` | no |
| validator script | `.github/scripts/validate_pr.py` | no |
| root file name in subdir | `backend/requirements.txt` | no |
| lockfile lookalike | `requirements.txt.orig` | no |

## Edge cases
- From spec:
  - A fork PR gets a read-only token. GitHub enforces this, so no repository test covers it.
  - A PR with a merge conflict does not start the workflows. GitHub enforces this.
- Additional adversarial cases:
  - `test_adversarial_pull_request_target_file_is_detected` writes temporary workflow files to `tmp_path`. It uses `pull_request_target` in map, string and list form, and next to `pull_request`.
  - `test_adversarial_trigger_reverted_to_pull_request_target` changes the trigger of each loaded workflow back to `pull_request_target`.
  - `test_adversarial_checkout_step_is_detected` adds `actions/checkout`, `actions/checkout` with the PR head SHA, `gh pr checkout` and `git fetch` steps.
  - `test_adversarial_auto_approve_condition_lost_or_weakened` removes the `if:`, drops the owner check, removes the parentheses and uses an always-true check.
  - `test_adversarial_dependabot_condition_lost_or_weakened` removes or weakens the `if:` of each job.
  - `test_adversarial_dependabot_filter_mutation_is_detected` applies 9 mutations to a copy of the script. The table below lists them.
  - `test_adversarial_permissions_raised` adds `contents: write` to the auto-approve workflow and `write-all` to the `auto-manage` job.

## Filter mutations
Each mutation test first asserts that the real script has no problems. Then it asserts that the mutated script has the problem below.

| Mutation | Failing check or case |
| --- | --- |
| added-forbidden-path (`backend/app/main.py` in the Set) | allowed root files, one forbidden, mixed allowed and forbidden |
| every-to-some | mixed allowed and forbidden, mixed forbidden first |
| yaml-extension-check-removed | non-YAML under workflows, YAML suffix not at end |
| empty-guard-removed | empty |
| empty-guard-always-true | empty |
| extra-allowed-prefix (`backend/`) | one forbidden, mixed allowed and forbidden, nested workflows dir, root file name in subdir |
| workflows-prefix-relaxed (`.github/`) | workflows prefix lookalike, other .github file |
| unknown-helper (`isSafe(files)`) | unparsable |
| output-forced-true | output |

## Mutation check against the workflow file
- We applied each of the 9 mutations to a copy of `auto-manage-dependabot-prs.yml`. Then we ran the Dependabot tests that are not adversarial.
- On the real file, all 24 of those tests pass.
- On each mutated file, `test_dependabot_conditions_steps_and_no_checkout` and `test_dependabot_filter_allowlist_and_predicate_are_exact` fail.
- On each mutated file except output-forced-true, at least one `test_dependabot_filter_decides_eligibility` case also fails.

## Notes
- Flaky risks: None.
- Determinism considerations: The tests read repository files and temporary files only. They use no network.
- The adversarial tests mutate a copy of the loaded YAML, or write temporary workflow files. Then they apply the same checkers that pass on the real files.
- We ran the checkers against the workflows from `main` before the change. They reported only the trigger.
- Manual check: after merge, confirm that the next Hermes PR and the next Dependabot PR get an approval from `github-actions[bot]`.
