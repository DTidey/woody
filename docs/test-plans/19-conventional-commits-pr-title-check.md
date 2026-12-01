# Test Plan: conventional-commits-pr-title-check

Path: `docs/test-plans/19-conventional-commits-pr-title-check.md`
Spec: `docs/specs/19-conventional-commits-pr-title-check.md`

## What changed
- `AGENTS.md` has the new section `## Commit and PR Title Convention`.
- `## PR Requirements` in `AGENTS.md` has a PR title line.
- The new workflow `.github/workflows/pr-title-check.yml` checks PR titles with `amannn/action-semantic-pull-request@v6`.
- The new file `tests/test_pr_title_check.py` covers the workflow, the title rule and `AGENTS.md`.

## Acceptance criteria coverage
- AC1: `test_agents_md_documents_commit_and_pr_title_convention` asserts these items:
  - The section exists before `## PR Requirements`.
  - The section names Conventional Commits 1.0.0 and the header format.
  - The section lists the 11 types.
  - The section states the 72-character limit, the `BREAKING CHANGE:` footer and the Dependabot exemption.
- AC2: `test_agents_md_pr_requirements_reference_title_check` asserts the PR title line in `## PR Requirements`. It also asserts that `## GitHub Enforcement` does not name `PR Title Check`.
- AC3: `test_workflow_name_and_trigger` asserts the workflow name and the four `pull_request` types.
- AC4: `test_workflow_permissions_are_read_only_and_no_checkout` asserts these items:
  - The top-level permissions are `pull-requests: read` only.
  - The job has no permissions of its own.
  - No step uses a checkout action or a `run:` command.
- AC5: `test_workflow_job_skips_dependabot` asserts the job name, `runs-on` and the Dependabot `if`.
- AC6: `test_workflow_uses_semantic_pull_request_action` asserts these items:
  - The action and a major version tag.
  - The `GITHUB_TOKEN` env.
  - The 11 types in order.
  - `requireScope: false`.
  - The `subjectPattern` and the `subjectPatternError` text.
- AC7: `test_title_rule` applies the action header format, the type list and `subjectPattern` with Python `re`. The cases are:
  - Pass: `feat: add x`, `fix(api): read Yahoo's data`, `feat!: drop py3.11`, `feat(api)!: drop field`.
  - Fail: `Feat: add x`, `feat: Add x`, `update readme`, `feature: add x`, `feat:add x`, `Bump fastapi from 0.163.1 to 0.165.0`.
- AC8: Run `make lint`, `make test` and `make security`.

## Edge cases
- From spec:
  - A Dependabot PR skips the job. The `if` assertion covers this.
  - A title edit starts a new check run. The `edited` trigger type covers this.
- Additional adversarial cases:
  - A Dependabot-style title `Bump ...` fails the rule. Thus the exemption depends on the job `if`, not on the title.
  - A `run:` step or a checkout step added later fails the AC4 test.

## Notes
- Flaky risks: None.
- Determinism considerations: The tests read files from the repository only. They use no network.
- The tests check the rule with Python `re`. The action uses JavaScript regular expressions. The two engines give the same result for these patterns.
- Manual check: this PR runs `PR Title Check / Validate PR title` on itself. Change the PR title to a bad title and confirm that the check fails.
