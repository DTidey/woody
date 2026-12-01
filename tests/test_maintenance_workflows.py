from __future__ import annotations

import ast
import copy
import re
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

WORKFLOWS_DIR = Path(".github/workflows")
AUTO_APPROVE_PATH = WORKFLOWS_DIR / "auto-approve-own-prs.yml"
DEPENDABOT_PATH = WORKFLOWS_DIR / "auto-manage-dependabot-prs.yml"

AUTO_APPROVE_IF = (
    "github.event.pull_request.user.login == github.repository_owner && "
    "(startsWith(github.event.pull_request.head.ref, 'codex/') || "
    "startsWith(github.event.pull_request.head.ref, 'hermes/'))"
)
DEPENDABOT_PREFLIGHT_IF = (
    "github.event.pull_request.user.login == 'dependabot[bot]' && "
    "startsWith(github.event.pull_request.head.ref, 'dependabot/')"
)
DEPENDABOT_AUTO_MANAGE_IF = "needs.preflight.outputs.eligible == 'true'"
APPROVE_RUN = 'gh pr review "${{ github.event.pull_request.html_url }}" --approve'
MERGE_RUN = 'gh pr merge "${{ github.event.pull_request.html_url }}" --auto --squash'
GH_TOKEN_ENV = {"GH_TOKEN": "${{ github.token }}"}
ALLOWED_ROOT_FILES = [
    "pyproject.toml",
    "requirements.in",
    "requirements.txt",
    "requirements-dev.in",
    "requirements-dev.txt",
]
CHECKOUT_RUN_MARKERS = ("git checkout", "git fetch", "git clone", "gh pr checkout", "gh repo clone")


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


def _normalize(expression: str | None) -> str:
    return " ".join((expression or "").split())


def _checkout_steps(workflow: dict) -> list[str]:
    """Return a description of each step that checks out or fetches repository code."""
    found = []
    for job_id, job in workflow.get("jobs", {}).items():
        for step in job.get("steps", []):
            uses = str(step.get("uses", ""))
            run = str(step.get("run", ""))
            if "actions/checkout" in uses or any(marker in run for marker in CHECKOUT_RUN_MARKERS):
                found.append(f"{job_id}: {step.get('name', uses or run)}")
    return found


def _workflows_using_pull_request_target(directory: Path) -> list[str]:
    paths = sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])
    return [path.name for path in paths if "pull_request_target" in _triggers(_load(path))]


# The changed-files filter of the Dependabot `preflight` script. Python cannot run the JS,
# so `_extract_filter` reads the allowed root files from the `new Set([...])` literal and
# translates the `const eligible = ...;` expression into Python. Only a small, known subset
# of JS is translated, and the result must pass an AST whitelist before it is evaluated.
# Any other JS, for example a new helper call, makes the extraction fail.
SET_PATTERN = re.compile(r"const allowedRootFiles = new Set\(\[(?P<body>.*?)\]\);", re.S)
SET_BODY_PATTERN = re.compile(r'(?:\s*"[^"\\]*"\s*,)*\s*(?:"[^"\\]*"\s*)?')
ELIGIBLE_PATTERN = re.compile(r"const eligible =(?P<expr>.*?);", re.S)
ARROW_PATTERN = re.compile(r"files\.(?P<method>every|some)\(\s*\(\{\s*filename\s*\}\)\s*=>")
EXPECTED_ELIGIBLE = (
    "files.length > 0 && files.every(({ filename }) => allowedRootFiles.has(filename) || "
    '(filename.startsWith(".github/workflows/") && (filename.endsWith(".yml") || '
    'filename.endsWith(".yaml"))))'
)
ALLOWED_AST_NODES = (
    ast.Expression,
    ast.BoolOp,
    ast.And,
    ast.Or,
    ast.UnaryOp,
    ast.Not,
    ast.Compare,
    ast.Gt,
    ast.In,
    ast.Constant,
    ast.Name,
    ast.Load,
    ast.Store,
    ast.Call,
    ast.Attribute,
    ast.GeneratorExp,
    ast.comprehension,
)
ALLOWED_AST_NAMES = {"files", "filename", "allowed", "all", "any", "len"}
ALLOWED_AST_ATTRIBUTES = {"startswith", "endswith"}
# (case name, changed files, expected eligibility)
FILTER_CASES = [
    ("all allowed", ["pyproject.toml", "requirements.txt", "requirements-dev.txt"], True),
    *((f"root file {name}", [name], True) for name in ALLOWED_ROOT_FILES),
    ("workflow .yml", [".github/workflows/ci.yml"], True),
    ("workflow .yaml", [".github/workflows/ci.yaml"], True),
    ("workflow and root file", [".github/workflows/ci.yml", "requirements.in"], True),
    ("empty", [], False),
    ("one forbidden", ["backend/app/main.py"], False),
    ("mixed allowed and forbidden", ["requirements.txt", "backend/app/main.py"], False),
    ("mixed forbidden first", ["frontend/src/main.ts", "requirements.txt"], False),
    ("non-YAML under workflows", [".github/workflows/run.sh"], False),
    ("YAML suffix not at end", [".github/workflows/ci.yml.bak"], False),
    ("nested workflows dir", ["backend/.github/workflows/ci.yml"], False),
    ("workflows prefix lookalike", [".github/workflowsx/ci.yml"], False),
    ("other .github file", [".github/dependabot.yml"], False),
    ("validator script", [".github/scripts/validate_pr.py"], False),
    ("root file name in subdir", ["backend/requirements.txt"], False),
    ("lockfile lookalike", ["requirements.txt.orig"], False),
]


def _replace_arrow_calls(expr: str) -> str:
    """Translate `files.every|some(({ filename }) => BODY)` into `all|any(... for ...)`."""
    while match := ARROW_PATTERN.search(expr):
        depth, index = 1, match.end()
        while depth:
            if index >= len(expr):
                raise ValueError("unbalanced parentheses in eligible expression")
            depth += {"(": 1, ")": -1}.get(expr[index], 0)
            index += 1
        body = expr[match.end() : index - 1]
        func = "all" if match["method"] == "every" else "any"
        expr = f"{expr[: match.start()]}{func}(({body}) for filename in files){expr[index:]}"
    return expr


def _extract_filter(script: str) -> tuple[set[str], str, Callable[[list[str]], bool]]:
    set_match = SET_PATTERN.search(script)
    if not set_match or not SET_BODY_PATTERN.fullmatch(set_match["body"]):
        raise ValueError("allowedRootFiles is not a plain string Set literal")
    allowed = set(re.findall(r'"([^"\\]*)"', set_match["body"]))
    eligible_match = ELIGIBLE_PATTERN.search(script)
    if not eligible_match:
        raise ValueError("no `const eligible = ...;` expression")
    js_expr = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", _normalize(eligible_match["expr"])))
    expr = _replace_arrow_calls(js_expr)
    expr = re.sub(r"allowedRootFiles\.has\((\w+)\)", r"(\1 in allowed)", expr)
    expr = expr.replace("files.length", "len(files)")
    expr = expr.replace(".startsWith(", ".startswith(").replace(".endsWith(", ".endswith(")
    expr = expr.replace("&&", " and ").replace("||", " or ")
    expr = re.sub(r"!(?!=)", " not ", expr)
    expr = re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", expr))
    tree = ast.parse(expr.strip(), mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED_AST_NODES):
            raise ValueError(f"unsupported syntax in eligible expression: {type(node).__name__}")
        if isinstance(node, ast.Name) and node.id not in ALLOWED_AST_NAMES:
            raise ValueError(f"unknown name in eligible expression: {node.id}")
        if isinstance(node, ast.Attribute) and node.attr not in ALLOWED_AST_ATTRIBUTES:
            raise ValueError(f"unknown method in eligible expression: {node.attr}")
    code = compile(tree, "<eligible>", "eval")
    namespace = {"__builtins__": {}, "all": all, "any": any, "len": len, "allowed": allowed}

    def eligible(files: list[str]) -> bool:
        # The AST whitelist above limits what this eval can run.
        return bool(eval(code, {**namespace, "files": list(files)}))

    return allowed, js_expr, eligible


def _filter_problems(script: str) -> list[str]:
    """Return the name of each problem in the changed-files filter, or [] if it is intact."""
    try:
        allowed, _js_expr, eligible = _extract_filter(script)
    except (SyntaxError, ValueError) as error:
        return [f"unparsable: {error}"]
    problems = []
    if allowed != set(ALLOWED_ROOT_FILES):
        problems.append("allowed root files")
    problems.extend(name for name, files, expected in FILTER_CASES if eligible(files) != expected)
    if 'core.setOutput("eligible", eligible ? "true" : "false")' not in script:
        problems.append("output")
    return problems


def _dependabot_script(workflow: dict) -> str:
    return workflow["jobs"]["preflight"]["steps"][0]["with"]["script"]


def _auto_approve_problems(workflow: dict) -> list[str]:
    problems = []
    if _triggers(workflow) != {"pull_request": {"branches": ["main"]}}:
        problems.append("trigger")
    if workflow.get("permissions") != {"pull-requests": "write"}:
        problems.append("permissions")
    jobs = workflow.get("jobs", {})
    if list(jobs) != ["auto-approve"]:
        return [*problems, "jobs"]
    job = jobs["auto-approve"]
    if "permissions" in job:
        problems.append("job permissions")
    if _normalize(job.get("if")) != AUTO_APPROVE_IF:
        problems.append("if")
    expected_steps = [{"name": "Approve PR", "run": APPROVE_RUN, "env": GH_TOKEN_ENV}]
    if job.get("steps") != expected_steps:
        problems.append("steps")
    if _checkout_steps(workflow):
        problems.append("checkout")
    return problems


def _dependabot_problems(workflow: dict) -> list[str]:
    problems = []
    expected_trigger = {
        "pull_request": {
            "types": ["opened", "reopened", "synchronize", "ready_for_review"],
            "branches": ["main"],
        }
    }
    if _triggers(workflow) != expected_trigger:
        problems.append("trigger")
    if workflow.get("permissions") != {"contents": "write", "pull-requests": "write"}:
        problems.append("permissions")
    jobs = workflow.get("jobs", {})
    if list(jobs) != ["preflight", "auto-manage"]:
        return [*problems, "jobs"]
    preflight = jobs["preflight"]
    auto_manage = jobs["auto-manage"]
    if "permissions" in preflight or "permissions" in auto_manage:
        problems.append("job permissions")
    if _normalize(preflight.get("if")) != DEPENDABOT_PREFLIGHT_IF:
        problems.append("preflight if")
    if auto_manage.get("needs") != "preflight":
        problems.append("needs")
    if _normalize(auto_manage.get("if")) != DEPENDABOT_AUTO_MANAGE_IF:
        problems.append("auto-manage if")
    preflight_steps = preflight.get("steps", [])
    if [step.get("id") for step in preflight_steps] != ["filter"] or not str(
        preflight_steps[0].get("uses", "")
    ).startswith("actions/github-script@"):
        problems.append("preflight steps")
    else:
        script = preflight_steps[0].get("with", {}).get("script", "")
        if _filter_problems(script):
            problems.append("allowlist")
    expected_steps = [
        {"name": "Approve PR", "run": APPROVE_RUN, "env": GH_TOKEN_ENV},
        {"name": "Enable auto-merge", "run": MERGE_RUN, "env": GH_TOKEN_ENV},
    ]
    if auto_manage.get("steps") != expected_steps:
        problems.append("steps")
    if _checkout_steps(workflow):
        problems.append("checkout")
    return problems


# AC1: auto-approve workflow.


def test_auto_approve_trigger_and_permissions() -> None:
    workflow = _load(AUTO_APPROVE_PATH)
    assert workflow["name"] == "Auto-approve maintenance PRs"
    assert _triggers(workflow) == {"pull_request": {"branches": ["main"]}}
    assert workflow["permissions"] == {"pull-requests": "write"}


def test_auto_approve_condition_steps_and_no_checkout() -> None:
    workflow = _load(AUTO_APPROVE_PATH)
    job = workflow["jobs"]["auto-approve"]
    assert _normalize(job["if"]) == AUTO_APPROVE_IF
    assert job["runs-on"] == "ubuntu-latest"
    assert job["steps"] == [{"name": "Approve PR", "run": APPROVE_RUN, "env": GH_TOKEN_ENV}]
    assert _checkout_steps(workflow) == []
    assert "actions/checkout" not in AUTO_APPROVE_PATH.read_text(encoding="utf-8")
    assert _auto_approve_problems(workflow) == []


# AC2: Dependabot workflow.


def test_dependabot_trigger_and_permissions() -> None:
    workflow = _load(DEPENDABOT_PATH)
    assert workflow["name"] == "Auto-manage Dependabot PRs"
    assert _triggers(workflow) == {
        "pull_request": {
            "types": ["opened", "reopened", "synchronize", "ready_for_review"],
            "branches": ["main"],
        }
    }
    assert workflow["permissions"] == {"contents": "write", "pull-requests": "write"}


def test_dependabot_conditions_steps_and_no_checkout() -> None:
    workflow = _load(DEPENDABOT_PATH)
    preflight = workflow["jobs"]["preflight"]
    auto_manage = workflow["jobs"]["auto-manage"]
    assert _normalize(preflight["if"]) == DEPENDABOT_PREFLIGHT_IF
    assert preflight["outputs"] == {"eligible": "${{ steps.filter.outputs.eligible }}"}
    assert auto_manage["needs"] == "preflight"
    assert auto_manage["if"] == DEPENDABOT_AUTO_MANAGE_IF
    assert [step["name"] for step in auto_manage["steps"]] == ["Approve PR", "Enable auto-merge"]
    assert _checkout_steps(workflow) == []
    assert "actions/checkout" not in DEPENDABOT_PATH.read_text(encoding="utf-8")
    assert _dependabot_problems(workflow) == []


# AC3: no workflow uses pull_request_target.


def test_no_workflow_uses_pull_request_target() -> None:
    workflow_files = [*WORKFLOWS_DIR.glob("*.yml"), *WORKFLOWS_DIR.glob("*.yaml")]
    assert len(workflow_files) >= 5
    assert _workflows_using_pull_request_target(WORKFLOWS_DIR) == []
    for path in workflow_files:
        assert "pull_request_target" not in path.read_text(encoding="utf-8"), path


# AC4: adversarial cases. Each one mutates a copy of the real workflow or writes a
# temporary workflow file, then checks that the same checkers report the problem.


@pytest.mark.parametrize(
    "on_value",
    [
        {"pull_request_target": {"branches": ["main"]}},
        "pull_request_target",
        ["push", "pull_request_target"],
        {"pull_request": None, "pull_request_target": None},
    ],
)
def test_adversarial_pull_request_target_file_is_detected(tmp_path: Path, on_value: object) -> None:
    (tmp_path / "ok.yml").write_text(
        yaml.safe_dump({"on": {"pull_request": None}, "jobs": {}}), encoding="utf-8"
    )
    (tmp_path / "bad.yaml").write_text(
        yaml.safe_dump({"on": on_value, "jobs": {}}), encoding="utf-8"
    )
    assert _workflows_using_pull_request_target(tmp_path) == ["bad.yaml"]


def test_adversarial_trigger_reverted_to_pull_request_target() -> None:
    approve = _load(AUTO_APPROVE_PATH)
    approve[True] = {"pull_request_target": approve[True]["pull_request"]}
    assert "trigger" in _auto_approve_problems(approve)

    dependabot = _load(DEPENDABOT_PATH)
    dependabot[True] = {"pull_request_target": dependabot[True]["pull_request"]}
    assert "trigger" in _dependabot_problems(dependabot)


@pytest.mark.parametrize(
    "step",
    [
        {"uses": "actions/checkout@v6"},
        {
            "uses": "actions/checkout@v6",
            "with": {"ref": "${{ github.event.pull_request.head.sha }}"},
        },
        {"name": "Fetch PR", "run": 'gh pr checkout "${{ github.event.pull_request.number }}"'},
        {"name": "Fetch head", "run": "git fetch origin pull/1/head && git checkout FETCH_HEAD"},
    ],
)
def test_adversarial_checkout_step_is_detected(step: dict) -> None:
    approve = _load(AUTO_APPROVE_PATH)
    approve["jobs"]["auto-approve"]["steps"].insert(0, copy.deepcopy(step))
    assert _checkout_steps(approve) != []
    assert "checkout" in _auto_approve_problems(approve)

    dependabot = _load(DEPENDABOT_PATH)
    dependabot["jobs"]["preflight"]["steps"].insert(0, copy.deepcopy(step))
    assert _checkout_steps(dependabot) != []
    assert "checkout" in _dependabot_problems(dependabot)


@pytest.mark.parametrize(
    "condition",
    [
        None,
        "startsWith(github.event.pull_request.head.ref, 'hermes/')",
        # Without parentheses, `&&` binds first and any author's hermes/ branch passes.
        "github.event.pull_request.user.login == github.repository_owner && "
        "startsWith(github.event.pull_request.head.ref, 'codex/') || "
        "startsWith(github.event.pull_request.head.ref, 'hermes/')",
        "github.event.pull_request.user.login != 'nobody'",
    ],
)
def test_adversarial_auto_approve_condition_lost_or_weakened(condition: str | None) -> None:
    approve = _load(AUTO_APPROVE_PATH)
    job = approve["jobs"]["auto-approve"]
    if condition is None:
        del job["if"]
    else:
        job["if"] = condition
    assert _auto_approve_problems(approve) == ["if"]


@pytest.mark.parametrize(
    ("job_id", "condition", "problem"),
    [
        ("preflight", None, "preflight if"),
        (
            "preflight",
            "startsWith(github.event.pull_request.head.ref, 'dependabot/')",
            "preflight if",
        ),
        ("auto-manage", None, "auto-manage if"),
        ("auto-manage", "always()", "auto-manage if"),
    ],
)
def test_adversarial_dependabot_condition_lost_or_weakened(
    job_id: str, condition: str | None, problem: str
) -> None:
    dependabot = _load(DEPENDABOT_PATH)
    job = dependabot["jobs"][job_id]
    if condition is None:
        del job["if"]
    else:
        job["if"] = condition
    assert _dependabot_problems(dependabot) == [problem]


def test_dependabot_filter_allowlist_and_predicate_are_exact() -> None:
    script = _dependabot_script(_load(DEPENDABOT_PATH))
    allowed, js_expr, _eligible = _extract_filter(script)
    assert allowed == set(ALLOWED_ROOT_FILES)
    assert js_expr == EXPECTED_ELIGIBLE
    assert 'core.setOutput("eligible", eligible ? "true" : "false")' in script
    assert _filter_problems(script) == []


@pytest.mark.parametrize(
    ("files", "expected"),
    [(files, expected) for _name, files, expected in FILTER_CASES],
    ids=[name for name, _files, _expected in FILTER_CASES],
)
def test_dependabot_filter_decides_eligibility(files: list[str], expected: bool) -> None:
    _allowed, _js_expr, eligible = _extract_filter(_dependabot_script(_load(DEPENDABOT_PATH)))
    assert eligible(files) is expected


# Each mutation widens or breaks the changed-files filter. (id, old text, new text,
# a problem that `_filter_problems` must report for the mutated script)
FILTER_MUTATIONS = [
    (
        "added-forbidden-path",
        '"pyproject.toml",',
        '"pyproject.toml",\n  "backend/app/main.py",',
        "allowed root files",
    ),
    ("every-to-some", "files.every(", "files.some(", "mixed allowed and forbidden"),
    (
        "yaml-extension-check-removed",
        ' &&\n  (filename.endsWith(".yml") || filename.endsWith(".yaml"))',
        "",
        "non-YAML under workflows",
    ),
    ("empty-guard-removed", "files.length > 0 &&", "", "empty"),
    ("empty-guard-always-true", "files.length > 0", "true", "empty"),
    (
        "extra-allowed-prefix",
        "allowedRootFiles.has(filename) ||",
        'allowedRootFiles.has(filename) || filename.startsWith("backend/") ||',
        "one forbidden",
    ),
    (
        "workflows-prefix-relaxed",
        'filename.startsWith(".github/workflows/")',
        'filename.startsWith(".github/")',
        "other .github file",
    ),
    (
        "unknown-helper",
        "const eligible =",
        "const eligible = isSafe(files) ||",
        "unparsable",
    ),
    ("output-forced-true", 'eligible ? "true" : "false"', '"true"', "output"),
]


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [mutation[1:] for mutation in FILTER_MUTATIONS],
    ids=[mutation[0] for mutation in FILTER_MUTATIONS],
)
def test_adversarial_dependabot_filter_mutation_is_detected(
    old: str, new: str, problem: str
) -> None:
    real = _load(DEPENDABOT_PATH)
    real_script = _dependabot_script(real)
    assert _filter_problems(real_script) == []
    assert _dependabot_problems(real) == []

    mutated = copy.deepcopy(real)
    step = mutated["jobs"]["preflight"]["steps"][0]
    collapsed = re.sub(r"\s+", " ", real_script)
    old_pattern = r"\s+".join(re.escape(part) for part in old.split())
    assert re.search(old_pattern, real_script), f"mutation target not found: {old!r} in {collapsed}"
    step["with"]["script"] = re.sub(old_pattern, lambda _match: new, real_script, count=1)
    problems = _filter_problems(step["with"]["script"])
    assert any(found.startswith(problem) for found in problems), problems
    assert _dependabot_problems(mutated) == ["allowlist"]


def test_adversarial_permissions_raised() -> None:
    approve = _load(AUTO_APPROVE_PATH)
    approve["permissions"]["contents"] = "write"
    assert _auto_approve_problems(approve) == ["permissions"]

    dependabot = _load(DEPENDABOT_PATH)
    dependabot["jobs"]["auto-manage"]["permissions"] = "write-all"
    assert _dependabot_problems(dependabot) == ["job permissions"]
