from __future__ import annotations

import copy
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

CI_PATH = Path(".github/workflows/ci.yml")
EXPECTED_TRIGGERS = {
    "pull_request": {"types": ["opened", "edited", "synchronize", "reopened"]},
    "push": {"branches": ["main"]},
}
VALIDATE_STEP_NAME = "Validate PR template and spec linkage"
VALIDATE_STEP_IF = "github.event_name == 'pull_request'"
VALIDATE_STEP_RUN = "python .github/scripts/validate_pr.py"


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _triggers(workflow: dict) -> dict:
    # PyYAML (YAML 1.1) parses the bare key `on` as boolean True.
    triggers = workflow.get("on", workflow.get(True))
    if isinstance(triggers, str):
        return {triggers: None}
    if isinstance(triggers, list):
        return dict.fromkeys(triggers)
    return triggers or {}


def _validate_steps(job: dict) -> list[dict]:
    return [step for step in job.get("steps", []) if step.get("name") == VALIDATE_STEP_NAME]


def _ci_problems(workflow: dict) -> list[str]:
    """Return the name of each problem in the CI workflow, or [] if it is intact."""
    problems = []
    if _triggers(workflow) != EXPECTED_TRIGGERS:
        problems.append("trigger")
    if workflow.get("name") != "CI":
        problems.append("name")
    jobs = workflow.get("jobs", {})
    # The required status check is `CI / test`: workflow name `CI`, job id `test`.
    if list(jobs) != ["test"]:
        return [*problems, "jobs"]
    job = jobs["test"]
    # A job-level `if:` can skip the job, and a skipped required check counts as passed.
    if "if" in job:
        problems.append("job if")
    steps = _validate_steps(job)
    if len(steps) != 1:
        problems.append("validate step")
    else:
        step = steps[0]
        if step.get("if") != VALIDATE_STEP_IF or step.get("run", "").strip() != VALIDATE_STEP_RUN:
            problems.append("validate step")
    return problems


# AC1: the pull_request activity types and the push branches are exact.


def test_ci_triggers_are_exact() -> None:
    workflow = _load(CI_PATH)
    triggers = _triggers(workflow)
    assert list(triggers) == ["pull_request", "push"]
    assert triggers["pull_request"] == {"types": ["opened", "edited", "synchronize", "reopened"]}
    assert triggers["push"] == {"branches": ["main"]}
    assert "pull_request_target" not in CI_PATH.read_text(encoding="utf-8")


# AC2: the required check `CI / test` runs the PR validator on every pull_request event.


def test_ci_required_check_runs_pr_validator() -> None:
    workflow = _load(CI_PATH)
    assert workflow["name"] == "CI"
    assert list(workflow["jobs"]) == ["test"]
    job = workflow["jobs"]["test"]
    assert "if" not in job
    steps = _validate_steps(job)
    assert len(steps) == 1
    assert steps[0]["if"] == VALIDATE_STEP_IF
    assert steps[0]["run"].strip() == VALIDATE_STEP_RUN
    assert _ci_problems(workflow) == []


# AC3: adversarial cases. Each one mutates a copy of the real workflow, then checks
# that the checker reports the problem. The real workflow must have no problems.


def _remove_type(action: str) -> Callable[[dict], None]:
    def mutate(workflow: dict) -> None:
        workflow[True]["pull_request"]["types"].remove(action)

    return mutate


def _set_pull_request(value: object) -> Callable[[dict], None]:
    def mutate(workflow: dict) -> None:
        workflow[True]["pull_request"] = copy.deepcopy(value)

    return mutate


def _to_pull_request_target(workflow: dict) -> None:
    triggers = workflow[True]
    workflow[True] = {
        "pull_request_target": triggers["pull_request"],
        "push": triggers["push"],
    }


def _set_push_branches(workflow: dict) -> None:
    workflow[True]["push"]["branches"] = ["main", "develop"]


def _remove_push(workflow: dict) -> None:
    del workflow[True]["push"]


def _rename_job(workflow: dict) -> None:
    workflow["jobs"] = {"build": workflow["jobs"]["test"]}


def _skip_job_on_edited(workflow: dict) -> None:
    workflow["jobs"]["test"]["if"] = "github.event.action != 'edited'"


def _remove_validate_step(workflow: dict) -> None:
    job = workflow["jobs"]["test"]
    job["steps"] = [step for step in job["steps"] if step.get("name") != VALIDATE_STEP_NAME]


def _skip_validate_step_on_edited(workflow: dict) -> None:
    step = _validate_steps(workflow["jobs"]["test"])[0]
    step["if"] = "github.event_name == 'pull_request' && github.event.action != 'edited'"


# (id, mutation, problem that `_ci_problems` must report)
CI_MUTATIONS = [
    ("edited-missing", _remove_type("edited"), "trigger"),
    ("synchronize-missing", _remove_type("synchronize"), "trigger"),
    ("types-removed-defaults-apply", _set_pull_request(None), "trigger"),
    ("types-key-dropped", _set_pull_request({}), "trigger"),
    (
        "extra-type-added",
        _set_pull_request({"types": ["opened", "edited", "synchronize", "reopened", "labeled"]}),
        "trigger",
    ),
    ("pull-request-target", _to_pull_request_target, "trigger"),
    ("push-branches-widened", _set_push_branches, "trigger"),
    ("push-removed", _remove_push, "trigger"),
    ("job-renamed", _rename_job, "jobs"),
    ("job-skipped-on-edited", _skip_job_on_edited, "job if"),
    ("validate-step-removed", _remove_validate_step, "validate step"),
    ("validate-step-skipped-on-edited", _skip_validate_step_on_edited, "validate step"),
]


@pytest.mark.parametrize(
    ("mutate", "problem"),
    [mutation[1:] for mutation in CI_MUTATIONS],
    ids=[mutation[0] for mutation in CI_MUTATIONS],
)
def test_adversarial_ci_mutation_is_detected(mutate: Callable[[dict], None], problem: str) -> None:
    real = _load(CI_PATH)
    assert _ci_problems(real) == []

    mutated = copy.deepcopy(real)
    mutate(mutated)
    assert mutated != real
    assert _ci_problems(mutated) == [problem]


@pytest.mark.parametrize(
    "on_value",
    [
        "pull_request",
        ["pull_request", "push"],
        {"pull_request": None, "push": {"branches": ["main"]}},
    ],
    ids=["string", "list", "map-without-types"],
)
def test_adversarial_default_types_file_is_detected(tmp_path: Path, on_value: object) -> None:
    real = _load(CI_PATH)
    del real[True]
    real["on"] = on_value
    path = tmp_path / "ci.yml"
    path.write_text(yaml.safe_dump(real, sort_keys=False), encoding="utf-8")
    assert _ci_problems(_load(path)) == ["trigger"]
