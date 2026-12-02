## PR title
- `ci: re-run ci when a pr description is edited`

## Summary
- CI did not run again when a user edited the PR description. Thus the `validate_pr.py` result was out of date after an edit.
- Add the `edited` activity type to the `pull_request` trigger in `ci.yml`. The types are now `opened`, `edited`, `synchronize` and `reopened`.
- The `push` trigger, the permissions, the job and the steps do not change.
- The required check names do not change. The full `test` job runs again on an edit, so `CI / test` shows the new result.
- Add `tests/test_ci_workflow.py` with 17 YAML-based tests, including 15 adversarial cases.

## Spec
- Spec: `docs/specs/21-ci-pr-description-edited.md`
- Test plan: `docs/test-plans/21-ci-pr-description-edited.md`
- PR draft path: `.ai/pr-description/21-ci-pr-description-edited.md`

## Acceptance criteria
- [x] AC1: `ci.yml` triggers on `pull_request` with the types `opened`, `edited`, `synchronize` and `reopened`, and on `push` with `branches: [main]`.
- [x] AC2: The required check `CI / test` runs `validate_pr.py` on every `pull_request` event, `edited` included. The job has no `if:`.
- [x] AC3: Adversarial cases cover these mutations:
  - `edited` removed.
  - `types` removed, so that the default types apply.
  - `pull_request_target`.
  - Wider or removed `push` branches.
  - A renamed job, a skipped job and a removed or skipped validate step.
- [x] AC4: `make lint`, `make test` and `make security` pass. `validate_pr.py` passes for this PR draft and fails with one acceptance criterion unticked.

## Security review
- [x] Security considerations were reviewed and updated in the linked spec
- [x] No meaningful security impact
- [ ] Auth/authz behavior changed
- [ ] Secrets or credential handling changed
- [ ] Input validation, data exposure, file access, network access, or dependencies changed
- Reviewer focus:
  - The permissions stay `contents: read`. The trigger stays `pull_request`.
  - Confirm that the job has no `if:` that skips `edited`. A skipped required check reports "Success".

## Validation
- [x] `make lint`
- [x] `make test`
- [x] `make security`
- Additional commands:
  - `python .github/scripts/validate_pr.py` with a local event payload for this PR draft. It passes. With AC2 unticked, it fails.
  - 5 mutations of the real `ci.yml` make the regular tests in `tests/test_ci_workflow.py` fail.

## GitHub checks
- Required checks for `main`:
  - `CI / test`
  - `CodeQL / analyze`

## Changelog
- [x] Added to `CHANGELOG.md` under `## Unreleased`, to call out this change before the next explicit release.

## Open Risks
- `edited` also fires on a title edit and on a base branch change. Each edit starts one full CI run. We did not measure the run time.
- Several quick edits start several runs for the same head commit. The runs can possibly finish in a different order than the edits. A `concurrency` group with `cancel-in-progress` removes this risk. We recommend it as a separate change.
