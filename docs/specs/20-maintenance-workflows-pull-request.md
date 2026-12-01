# Maintenance Workflows on pull_request

**Spec file:** `docs/specs/20-maintenance-workflows-pull-request.md`
**Spec slug:** maintenance-workflows-pull-request
**Status:** Done
**Owner:** Claude
**Date:** 2026-12-01

## Problem statement
- From 2026-12-02, GitHub Actions blocks `pull_request_target` events by default in all public repositories. Source: https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2/
- `DTidey/woody` is a public repository.
- Two workflows still use `pull_request_target`:
  - `.github/workflows/auto-manage-dependabot-prs.yml` approves eligible Dependabot PRs and enables squash auto-merge.
  - `.github/workflows/auto-approve-own-prs.yml` approves the repository owner's PRs from `codex/` and `hermes/` branches.
- The `main` ruleset needs 1 approval. The repository owner cannot approve their own PRs. Without these two workflows, Dependabot, Codex and Hermes PRs cannot merge.

## Scope
In scope:
- Change the trigger of the two workflows from `pull_request_target` to `pull_request`.
- Add a comment to each workflow that forbids checkout steps and steps that run PR code.
- Add `tests/test_maintenance_workflows.py`.
- Update the trigger assertions in `tests/test_security_workflow_docs.py`.
- Update packet 17 text that describes the auto-approve trigger as `pull_request_target`.
- Record the change in `CHANGELOG.md` under `## Unreleased`.

Out of scope / non-goals:
- Changes to `ci.yml`, `codeql.yml`, `pr-title-check.yml` and `.github/dependabot.yml`.
- Changes to the permissions, `if:` conditions or steps of the two workflows.
- Repository settings, rulesets and Actions event policies. The repository owner manages them.
- A release.

## Assumptions
- The next available packet prefix is `20`. `19-conventional-commits-pr-title-check` uses `19`.
- The repository setting "Allow GitHub Actions to create and approve pull requests" is on. The current workflows approve PRs, so this setting is on.
- The repository setting for the default `GITHUB_TOKEN` permissions does not matter. The workflow `permissions:` key sets the permissions.
- Only the repository owner has write access to the repository. The owner's Codex and Hermes agents push branches with the owner's credentials.

## GitHub documentation findings
The packet relies on these documented facts. We checked them on 2026-12-01.

1. Dependabot PRs under `pull_request`:
   - "By default, GitHub Actions workflows triggered by Dependabot get a `GITHUB_TOKEN` with read-only permissions." Source: https://docs.github.com/en/code-security/dependabot/troubleshooting-dependabot/troubleshooting-dependabot-on-github-actions
   - "You can use the `permissions` key in your workflow to increase the access for the token." Source: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions
   - The GitHub examples for Dependabot auto-approve and auto-merge use `on: pull_request` with `pull-requests: write` and `contents: write`. They run `gh pr review --approve` and `gh pr merge --auto`. Source: https://docs.github.com/en/code-security/dependabot/working-with-dependabot/automating-dependabot-with-github-actions
   - Dependabot runs get Dependabot secrets only, not Actions secrets. The two workflows use only `github.token`, so this rule has no effect on them.
2. Owner PRs from same-repository branches under `pull_request`:
   - GitHub changes write permissions to read only for PRs from forks. Same-repository branches are not forks, so the `permissions:` key applies. Source: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions
   - The setting "Allow GitHub Actions to create and approve pull requests" controls whether `GITHUB_TOKEN` can approve PRs. Source: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository
   - The approval comes from `github-actions[bot]`, not from the PR author. Thus the rule against self-approval does not block it. The trigger does not change this.
3. Workflow file version:
   - For `pull_request`, `GITHUB_SHA` is the last merge commit and `GITHUB_REF` is `refs/pull/PULL_REQUEST_NUMBER/merge`. Source: https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows#pull_request
   - `pull_request_target` "runs in the context of the default branch of the base repository, rather than in the context of the merge commit, as the `pull_request` event does." Source: the same page.
   - Thus a PR that edits one of the two workflows runs its own edited version. The "Security considerations" section explains the effect.

## Ambiguities surfaced
- The GitHub docs do not say in one sentence which workflow file version runs for `pull_request`. We take it from the merge commit context above.
- Workflows do not run on `pull_request` activity when the PR has a merge conflict. `pull_request_target` workflows run in that case. Source: https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows#pull_request Thus approval waits until the conflict is resolved. The PR cannot merge before then, so we accept this.

## Proposed behavior / API
### Public interface
- Files/modules affected:
  - `.github/workflows/auto-manage-dependabot-prs.yml`
  - `.github/workflows/auto-approve-own-prs.yml`
  - `tests/test_maintenance_workflows.py`
  - `tests/test_security_workflow_docs.py`
  - `docs/specs/17-auto-approve-hermes-branches.md`
  - `docs/test-plans/17-auto-approve-hermes-branches.md`
  - `.ai/pr-description/17-auto-approve-hermes-branches.md`
  - `CHANGELOG.md`

### Inputs / outputs
- Inputs:
  - Auto-approve: `pull_request` events for PRs into `main`, with the default types `opened`, `synchronize` and `reopened`.
  - Dependabot: `pull_request` events of the types `opened`, `reopened`, `synchronize` and `ready_for_review` for PRs into `main`.
- Outputs: the same approvals and auto-merge requests as before.
- Error handling: unchanged. A failed `gh` command fails the job.

## Acceptance criteria
- AC1: `.github/workflows/auto-approve-own-prs.yml` triggers on `pull_request` with `branches: [main]` and no other trigger. These items are unchanged:
  - The top-level permissions `pull-requests: write`, and no job-level permissions.
  - The job `if:` that requires the repository owner as PR author and a head ref that starts with `codex/` or `hermes/`.
  - The single step `Approve PR`.
  - No step checks out code or runs PR code.
- AC2: `.github/workflows/auto-manage-dependabot-prs.yml` triggers on `pull_request` with the types `opened`, `reopened`, `synchronize` and `ready_for_review` and `branches: [main]`. These items are unchanged:
  - The top-level permissions `contents: write` and `pull-requests: write`, and no job-level permissions.
  - The `preflight` job `if:` that requires `dependabot[bot]` as PR author and a head ref that starts with `dependabot/`.
  - The changed-files filter in the `preflight` script. The allowed root files are exactly `pyproject.toml`, `requirements.in`, `requirements.txt`, `requirements-dev.in` and `requirements-dev.txt`. A PR is eligible only when these conditions are true:
    - The PR changes at least one file.
    - Every changed file is an allowed root file, or a file directly or indirectly under `.github/workflows/` that ends in `.yml` or `.yaml`.
    - The script sets the output `eligible` to the result.
  - The `auto-manage` job `needs: preflight` and `if: needs.preflight.outputs.eligible == 'true'`.
  - The steps `Approve PR` and `Enable auto-merge`.
  - No step checks out code or runs PR code.
- AC3: No workflow file in `.github/workflows/` uses `pull_request_target`.
- AC4: `tests/test_maintenance_workflows.py` loads the workflow YAML with PyYAML and asserts AC1 to AC3. For the changed-files filter, the tests do these things:
  - They read the allowed root files and the `eligible` expression from the script, without Node. They assert the exact set and the exact expression.
  - They translate the expression into Python and run it on file lists. The lists include all allowed files, an empty list, one forbidden file, allowed and forbidden files together, and a non-YAML file under `.github/workflows/`.
  - They reject any expression that contains JS outside the known subset.
- AC5: `tests/test_maintenance_workflows.py` has these adversarial cases:
  - A workflow file that still uses `pull_request_target`, in map, string and list form.
  - A trigger that is changed back to `pull_request_target`.
  - An added checkout step, as `actions/checkout`, `gh pr checkout` or `git fetch`.
  - A lost or weakened `if:` in each job.
  - Filter mutations: an added forbidden root file, `every` changed to `some`, the `.yml`/`.yaml` check removed, the empty-list check removed or made always true, an extra allowed prefix, a wider `.github/` prefix, an unknown helper call, and an output forced to `true`.
  - Raised permissions.
- AC6: Packet 17 text and `tests/test_security_workflow_docs.py` no longer describe the two workflows as `pull_request_target`. `make lint`, `make test` and `make security` pass.

## Security considerations
- Auth/authz impact:
  - The permissions and `if:` conditions do not change.
  - Under `pull_request`, GitHub runs the workflow file from the PR merge commit. A PR that edits one of the two workflows runs its own edited version.
  - PRs from forks get a read-only token, and GitHub ignores the write permissions. An edited workflow in a fork PR cannot approve or merge.
  - A user with write access can push a branch that edits the workflow, for example to remove the `if:`. Then `github-actions[bot]` approves that user's PR. Under `pull_request_target`, this needed a workflow change on `main` first.
  - Thus the `if:` conditions limit the unedited workflow. Against an edited workflow, the limit is who has write access. Today only the repository owner has write access.
  - Dependabot PRs are treated as fork PRs. The `permissions:` key raises their token. Dependabot is the only author that passes the Dependabot `if:`.
- Input handling or injection risk: None. The `run:` steps interpolate only `html_url`, which GitHub generates. The `preflight` script reads file names from the API and does not pass them to a shell.
- Secrets or credential handling: The workflows use only `github.token`. They use no other secret. Dependabot runs get no Actions secrets, and the workflows need none.
- Data exposure or privacy impact: None.
- File system access impact: None. No job checks out the repository.
- Network or external service impact: None beyond the existing GitHub API calls.
- Dependency or supply-chain impact: A Dependabot PR that bumps `actions/github-script` runs the new version in that PR, with a write token. Under `pull_request_target`, the new version ran only after merge. The allowlist already auto-merges such bumps, so the trust in the action does not change.
- Security notes for reviewers/testers:
  - Confirm that no job has a checkout step or a step that runs PR code.
  - Confirm that the permissions and `if:` conditions are unchanged.
  - Before you give write access to another user, revisit this packet. One option is an Actions event policy that allows `pull_request_target` for these two workflow files only.

## Edge cases
- A PR from a fork that edits a workflow: the token is read-only, so the approve step fails.
- A PR with a merge conflict: the workflows do not run until the conflict is resolved.
- A PR that edits one of the two workflows: the edited version runs. This PR is an example.
- A Dependabot PR that changes a file outside the allowlist: `preflight` outputs `eligible=false` and the job `auto-manage` is skipped.

## Test guidance
- AC1 -> `tests/test_maintenance_workflows.py::test_auto_approve_trigger_and_permissions`, `test_auto_approve_condition_steps_and_no_checkout`
- AC2 -> `tests/test_maintenance_workflows.py::test_dependabot_trigger_and_permissions`, `test_dependabot_conditions_steps_and_no_checkout`, plus the AC4 filter tests
- AC3 -> `tests/test_maintenance_workflows.py::test_no_workflow_uses_pull_request_target`
- AC4 -> `tests/test_maintenance_workflows.py::test_dependabot_filter_allowlist_and_predicate_are_exact`, `test_dependabot_filter_decides_eligibility` (21 file-list cases)
- AC5 -> the `test_adversarial_*` tests in `tests/test_maintenance_workflows.py`, including `test_adversarial_dependabot_filter_mutation_is_detected` (9 mutations)
- AC6 -> `tests/test_security_workflow_docs.py::test_github_guardrails_files_exist_and_match_documented_checks`, `make lint`, `make test`, `make security`

## Decision log
- 2026-12-01: We use `pull_request`, not an Actions event policy for `pull_request_target`. Reasons:
  - GitHub documents `pull_request` for Dependabot auto-approve and auto-merge.
  - The change needs no repository setting.
  - Only the repository owner has write access, so the edited-workflow risk is small.
- 2026-12-01: The tests do not run the JS filter with Node, because the Python test run has no Node. The tests read the filter from the script and translate a small, known subset of JS into Python. An AST whitelist checks the result before it runs. Other JS makes the test fail.
- 2026-12-01: We keep the permissions at the workflow level, as before. A move to job-level permissions is out of scope.
