## PR title
- `ci: run auto-approve and dependabot workflows on pull_request`

## Summary
- From 2026-12-02, GitHub blocks `pull_request_target` by default in public repositories. `DTidey/woody` is public.
- Move `Auto-approve maintenance PRs` and `Auto-manage Dependabot PRs` from `pull_request_target` to `pull_request`.
- The permissions, `if:` conditions and steps do not change. No job checks out code.
- Add `tests/test_maintenance_workflows.py` with 54 YAML-based tests. They include these tests:
  - Behavior tests of the Dependabot changed-files filter.
  - Adversarial cases.
- After this PR, no workflow in `.github/workflows/` uses `pull_request_target`.

## Spec
- Spec: `docs/specs/20-maintenance-workflows-pull-request.md`
- Test plan: `docs/test-plans/20-maintenance-workflows-pull-request.md`
- PR draft path: `.ai/pr-description/20-maintenance-workflows-pull-request.md`

## Acceptance criteria
- [x] AC1: `auto-approve-own-prs.yml` triggers on `pull_request` with `branches: [main]`. The permissions, the owner and branch `if:`, the `Approve PR` step and the absence of checkout steps are unchanged.
- [x] AC2: `auto-manage-dependabot-prs.yml` triggers on `pull_request` with the same types and `branches: [main]`. These items are unchanged:
  - The permissions and both `if:` conditions.
  - The changed-files filter: the exact 5 allowed root files, the non-empty check, the `every` check and the `.yml`/`.yaml` rule for `.github/workflows/`.
  - The steps and the absence of checkout steps.
- [x] AC3: No workflow file in `.github/workflows/` uses `pull_request_target`.
- [x] AC4: The tests read the filter from the script without Node. They assert the exact allowed set and expression. They run the translated expression on 21 file lists.
- [x] AC5: Adversarial cases cover these items:
  - `pull_request_target` files and triggers.
  - Checkout steps.
  - Lost or weakened `if:` conditions.
  - 9 filter mutations, for example an added forbidden path, `every` changed to `some` and a removed `.yml`/`.yaml` check.
  - Raised permissions.
- [x] AC6: Packet 17 text and `tests/test_security_workflow_docs.py` no longer describe the two workflows as `pull_request_target`. `make lint`, `make test` and `make security` pass.

## Security review
- [x] Security considerations were reviewed and updated in the linked spec
- [ ] No meaningful security impact
- [x] Auth/authz behavior changed
- [ ] Secrets or credential handling changed
- [ ] Input validation, data exposure, file access, network access, or dependencies changed
- Reviewer focus:
  - Under `pull_request`, GitHub runs the workflow file from the PR merge commit. A PR that edits one of the two workflows runs its edited version.
  - Fork PRs get a read-only token, so an edited workflow in a fork PR cannot approve or merge.
  - A user with write access can edit the workflow in their own PR and get an approval. Today only the repository owner has write access.
  - Confirm that no job has a checkout step or a step that runs PR code.
  - The filter tests use `eval` on a translated expression. An AST whitelist checks the expression first. The code runs in tests only.

## Validation
- [x] `make lint`
- [x] `make test`
- [x] `make security`
- Additional commands:
  - `python .github/scripts/validate_pr.py` with a local event payload for this PR draft.
  - Each of the 9 filter mutations, applied to a copy of the workflow file, makes the regular Dependabot tests fail.

## GitHub checks
- Required checks for `main`:
  - `CI / test`
  - `CodeQL / analyze`

## Changelog
- [x] Added to `CHANGELOG.md` under `## Unreleased`, to call out this change before the next explicit release.

## Open Risks
- The `if:` conditions do not limit a write-access user who edits the workflow in their own PR. Before you give write access to another user, revisit this choice. One option is an Actions event policy that allows `pull_request_target` for these two workflow files only.
- A Dependabot PR that bumps `actions/github-script` runs the new version in that PR, with a write token.
- The workflows do not run on a PR with a merge conflict. Approval waits until the conflict is resolved.
- This PR edits both workflows, so it runs the new versions on itself. Until 2026-12-02, the `pull_request_target` versions from `main` also run. Thus this PR can get two approvals from `github-actions[bot]`.
- The filter tests translate only a small subset of JS. A valid but new form of the filter makes the tests fail. Then the change must also update the tests for the filter.
