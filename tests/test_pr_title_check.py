from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

WORKFLOW_PATH = Path(".github/workflows/pr-title-check.yml")
ALLOWED_TYPES = [
    "feat",
    "fix",
    "docs",
    "style",
    "refactor",
    "perf",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
]
# Default headerPattern of amannn/action-semantic-pull-request.
HEADER_PATTERN = re.compile(r"^(\w*)(?:\((.*)\))?!?: (.*)$")


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def _triggers(workflow: dict) -> dict:
    # PyYAML (YAML 1.1) parses the bare key `on` as boolean True.
    return workflow.get("on", workflow.get(True))


def _job(workflow: dict) -> dict:
    assert list(workflow["jobs"]) == ["main"]
    return workflow["jobs"]["main"]


def _action_inputs(workflow: dict) -> dict:
    steps = _job(workflow)["steps"]
    assert len(steps) == 1
    return steps[0]


def _title_is_valid(title: str, subject_pattern: str, types: list[str]) -> bool:
    match = HEADER_PATTERN.match(title)
    if not match:
        return False
    type_, _scope, subject = match.groups()
    if type_ not in types:
        return False
    return re.match(subject_pattern, subject) is not None


def test_workflow_name_and_trigger() -> None:
    workflow = _workflow()
    assert workflow["name"] == "PR Title Check"
    triggers = _triggers(workflow)
    assert list(triggers) == ["pull_request_target"]
    assert triggers["pull_request_target"]["types"] == [
        "opened",
        "edited",
        "synchronize",
        "reopened",
    ]


def test_workflow_permissions_are_read_only_and_no_checkout() -> None:
    workflow = _workflow()
    assert workflow["permissions"] == {"pull-requests": "read"}
    assert "permissions" not in _job(workflow)
    for step in _job(workflow)["steps"]:
        assert "checkout" not in str(step.get("uses", ""))
        assert "run" not in step
    assert "actions/checkout" not in WORKFLOW_PATH.read_text(encoding="utf-8")


def test_workflow_job_skips_dependabot() -> None:
    job = _job(_workflow())
    assert job["name"] == "Validate PR title"
    assert job["runs-on"] == "ubuntu-latest"
    assert job["if"] == "github.event.pull_request.user.login != 'dependabot[bot]'"


def test_workflow_uses_semantic_pull_request_action() -> None:
    step = _action_inputs(_workflow())
    # Match any major version so Dependabot action bumps do not break this check.
    assert re.fullmatch(r"amannn/action-semantic-pull-request@v\d+", step["uses"])
    assert step["env"] == {"GITHUB_TOKEN": "${{ secrets.GITHUB_TOKEN }}"}
    inputs = step["with"]
    assert inputs["types"].split() == ALLOWED_TYPES
    assert inputs["requireScope"] is False
    assert inputs["subjectPattern"] == "^(?![A-Z]).+$"
    assert "must not start with an uppercase letter" in " ".join(
        inputs["subjectPatternError"].split()
    )


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("feat: add x", True),
        ("fix(api): read Yahoo's data", True),
        ("feat!: drop py3.11", True),
        ("feat(api)!: drop field", True),
        ("Feat: add x", False),
        ("feat: Add x", False),
        ("update readme", False),
        ("feature: add x", False),
        ("feat:add x", False),
        ("Bump fastapi from 0.163.1 to 0.165.0", False),
    ],
)
def test_title_rule(title: str, expected: bool) -> None:
    inputs = _action_inputs(_workflow())["with"]
    types = inputs["types"].split()
    assert _title_is_valid(title, inputs["subjectPattern"], types) is expected


def test_agents_md_documents_commit_and_pr_title_convention() -> None:
    agents = Path("AGENTS.md").read_text(encoding="utf-8")
    heading = "## Commit and PR Title Convention"
    assert heading in agents
    assert agents.index(heading) < agents.index("## PR Requirements")
    section = agents.split(heading, 1)[1].split("\n## ", 1)[0]
    assert "Conventional Commits 1.0.0" in section
    assert "`<type>(<optional scope>): <subject>`" in section
    for type_ in ALLOWED_TYPES:
        assert f"`{type_}`" in section
    assert "72 characters" in section
    assert "BREAKING CHANGE:" in section
    assert "Dependabot" in section


def test_agents_md_pr_requirements_reference_title_check() -> None:
    agents = Path("AGENTS.md").read_text(encoding="utf-8")
    section = agents.split("## PR Requirements", 1)[1].split("\n## ", 1)[0]
    assert (
        "- PR title follows the Commit and PR Title Convention (checked by `PR Title Check`)."
        in section
    )
    enforcement = agents.split("## GitHub Enforcement", 1)[1].split("\n## ", 1)[0]
    assert "PR Title Check" not in enforcement
