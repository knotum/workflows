"""The rules the shared workflows have to keep - each of them invisible in a caller's diff.

``triage.yml`` runs with the org App's key for anyone who opens an issue, and for a PR from a branch of the calling
repo: its callers listen to ``issues``, which executes from ``main`` with access to secrets, even for an outsider,
and ``pull_request``. That is only safe while the workflow never checks out code and never lets event data reach a
shell (``docs/specs/project-intake.md``, platform contract). ``deploy.yml`` holds the Dokploy API key
and must run the deploy script of its own ref, never code of the calling repo; ``pr-check.yml`` likewise runs only
its own script. These tests turn a slip into a red ``check``.
"""

from __future__ import annotations

import re
import subprocess
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
TRIAGE = WORKFLOWS / "triage.yml"
DEPLOY = WORKFLOWS / "deploy.yml"
PR_CHECK = WORKFLOWS / "pr-check.yml"
ALL_WORKFLOWS = sorted(WORKFLOWS.glob("*.yml"))
# The workflows other repos call; ci.yml is this repo's own.
SHARED_WORKFLOWS = [TRIAGE, DEPLOY, PR_CHECK]
# The shared workflows that check out code: only this repo, at the ref the caller called.
CHECKING_OUT = [DEPLOY, PR_CHECK]
PINNED_ACTION = re.compile(r"^\s+(- )?uses: [\w.-]+/[\w.-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")
RUN_BLOCK = re.compile(r"^(?P<indent>\s*)(- )?run: \|$")


def _lines(workflow: Path) -> list[str]:
    return workflow.read_text().splitlines()


def _run_block_lines(workflow: Path, job: str | None = None) -> list[str]:
    script: list[str] = []
    block_indent: int | None = None
    for line in _job_lines(workflow, job) if job else _lines(workflow):
        if block_indent is not None and (not line.strip() or len(line) - len(line.lstrip()) > block_indent):
            script.append(line)
            continue
        match = RUN_BLOCK.match(line)
        block_indent = len(match["indent"]) if match else None
    return script


def _job_lines(workflow: Path, job: str) -> list[str]:
    lines = _lines(workflow)
    start = lines.index(f"  {job}:") + 1
    end = next((i for i, line in enumerate(lines[start:], start) if re.match(r"^  \w", line)), len(lines))
    return lines[start:end]


def _ids(workflows: list[Path]) -> list[str]:
    return [workflow.name for workflow in workflows]


@pytest.mark.parametrize("workflow", ALL_WORKFLOWS, ids=_ids(ALL_WORKFLOWS))
def test_every_action_is_pinned_by_sha(workflow: Path) -> None:
    uses = [line for line in _lines(workflow) if line.lstrip().removeprefix("- ").startswith("uses:")]

    assert uses
    assert [line for line in uses if not PINNED_ACTION.match(line)] == []


@pytest.mark.parametrize("workflow", ALL_WORKFLOWS, ids=_ids(ALL_WORKFLOWS))
def test_no_expression_reaches_a_shell(workflow: Path) -> None:
    assert [line for line in _run_block_lines(workflow) if "${{" in line] == []


@pytest.mark.parametrize("workflow", SHARED_WORKFLOWS, ids=_ids(SHARED_WORKFLOWS))
def test_a_shared_workflow_is_only_ever_called(workflow: Path) -> None:
    # A trigger of its own would run the workflow in this repo, which has neither the environment nor a board.
    lines = _lines(workflow)
    start = lines.index("on:") + 1
    end = next(i for i, line in enumerate(lines[start:], start) if line and not line.startswith(" "))
    triggers = [line.strip() for line in lines[start:end] if re.match(r"^  \w", line)]

    assert triggers == ["workflow_call:"]


def test_triage_never_checks_out_code() -> None:
    assert [line for line in _lines(TRIAGE) if "actions/checkout" in line] == []


def test_triage_has_run_blocks_to_guard() -> None:
    assert _run_block_lines(TRIAGE)


def test_triage_leaves_the_default_token_without_permissions() -> None:
    assert "permissions: {}" in _lines(TRIAGE)


def test_triage_narrows_the_app_token_to_the_board() -> None:
    requested = {line.strip() for line in _lines(TRIAGE) if line.lstrip().startswith("permission-")}

    assert requested == {
        "permission-organization-projects: write",
        "permission-issues: read",
        "permission-pull-requests: read",
    }


def test_triage_assigns_the_author_of_a_pull_request_only() -> None:
    # An assignee moves an issue from Backlog to Todo, and that is the maintainer's decision (knotum/workflows#38).
    job = _job_lines(TRIAGE, "assign-author")
    condition = " ".join(
        line.strip() for line in job[job.index("    if: >-") + 1 : job.index("    runs-on: ubuntu-latest")]
    )

    assert condition == (
        "github.event_name == 'pull_request' && github.event.action != 'closed' && "
        "github.event.pull_request.user.type != 'Bot'"
    )
    assert [line for line in job if "github.event.issue" in line] == []
    # Without `issues: write`, so the assignees are read from the pull request.
    assert [line.strip() for line in job if re.match(r"^      [\w-]+: (read|write)\b", line)] == [
        "pull-requests: write"
    ]
    assert any('"repos/$GITHUB_REPOSITORY/pulls/$NUMBER"' in line for line in job)


def test_triage_takes_the_module_from_the_callers_variable() -> None:
    # The file stays free of repo-specific values: which module a repo stands for is the caller's configuration.
    assert [line.strip() for line in _lines(TRIAGE) if line.lstrip().startswith("MODULE:")] == [
        "MODULE: ${{ vars.PROJECT_MODULE }}"
    ]


def test_triage_takes_the_project_owner_from_the_event() -> None:
    # actions/add-to-project compares the URL's owner case-sensitively with the item's owner and on a mismatch adds
    # a draft issue instead, which fails for an item that is already on the board. Only the event's own spelling of
    # the owner survives a change of the org login's case.
    assert [line.strip() for line in _lines(TRIAGE) if line.lstrip().startswith("PROJECT_URL:")] == [
        "PROJECT_URL: https://github.com/orgs/${{ github.event.repository.owner.login }}/projects/1"
    ]


@pytest.mark.parametrize("workflow", CHECKING_OUT, ids=_ids(CHECKING_OUT))
def test_checks_out_nothing_but_its_own_ref(workflow: Path) -> None:
    lines = _lines(workflow)
    checkouts = [i for i, line in enumerate(lines) if "actions/checkout" in line]

    assert len(checkouts) == 1
    step = [line.strip() for line in lines[checkouts[0] : checkouts[0] + 5]]
    assert "repository: ${{ job.workflow_repository }}" in step
    assert "ref: ${{ job.workflow_sha }}" in step
    assert "persist-credentials: false" in step


def test_deploy_hands_dokploy_the_callers_compose_of_the_released_commit() -> None:
    # Dokploy runs the compose it stores; only the released compose.yml may become that (knotum/workflows#5).
    lines = [line.strip() for line in _lines(DEPLOY)]

    assert "RELEASE_SHA: ${{ inputs.sha || github.sha }}" in lines
    assert "FILE: ${{ needs.resolve.outputs.file }}" in lines
    assert any('"repos/$REPOSITORY/contents/$FILE?ref=$1"' in line for line in lines)
    assert 'fetch_compose "$RELEASE_SHA" > "$RUNNER_TEMP/compose.yml"' in lines
    assert "COMPOSE_FILE: ${{ runner.temp }}/compose.yml" in lines
    # If both guards disappear from the script step it silently falls back to single-target behavior.
    step = lines[lines.index("- name: Deploy and verify") :]
    assert "EXPECTED_IMAGE: ${{ inputs.expected_image }}" in step
    assert "LEGACY_IMAGE: ${{ inputs.legacy_image }}" in step
    assert "EXPECTED_HEALTH_URL: ${{ inputs.expected_health_url }}" in step


def test_deploy_serializes_on_the_job_and_never_cancels() -> None:
    lines = _lines(DEPLOY)

    # A workflow-level group would make a caller that declares the same group wait for itself.
    assert [line for line in lines if line.startswith("concurrency:")] == []
    assert "      group: deploy-${{ needs.resolve.outputs.environment }}" in lines
    assert "      cancel-in-progress: false" in lines


def test_deploy_only_runs_for_main_in_the_resolved_environment() -> None:
    lines = _lines(DEPLOY)

    assert "    if: github.ref == 'refs/heads/main'" in lines
    assert "    environment: ${{ needs.resolve.outputs.environment }}" in lines
    assert "    needs: resolve" in lines
    assert "          ENVIRONMENT_NAME: ${{ inputs.environment_name }}" in lines


@pytest.mark.parametrize(
    ("target", "environment", "guard", "expected"),
    [
        ("", "", False, ("production", "compose.yml")),
        ("", "", True, ("production", "compose.yml")),
        ("second", "", True, ("production-second", "compose.second.yml")),
        ("second", "", False, None),
        ("../second", "", True, None),
        ("second\nfile=compose.yml", "", True, None),
        ("", "website", True, ("website", "compose.yml")),
        ("second", "dashboard", True, ("dashboard", "compose.second.yml")),
        ("", "website", False, None),
        ("second", "dashboard\nfile=compose.yml", True, None),
        ("second", " ", True, None),
        ("../second", "dashboard", True, None),
    ],
)
def test_resolve_binds_the_environment_and_file_before_approval(tmp_path, target, environment, guard, expected):
    # A bad selector must never route a second app to the default production service.
    output = tmp_path / "output"
    script = textwrap.dedent("\n".join(_run_block_lines(DEPLOY, "resolve")))
    result = subprocess.run(
        ["bash", "-ec", script],
        env={
            "TARGET": target,
            "ENVIRONMENT_NAME": environment,
            "EXPECTED_IMAGE": "ghcr.io/example/second" if guard else "",
            "EXPECTED_HEALTH_URL": "https://second.example.com/health" if guard else "",
            "GITHUB_OUTPUT": str(output),
        },
        check=False,
    )
    if expected is None:
        assert result.returncode != 0
        assert not output.exists()
    else:
        assert result.returncode == 0
        assert output.read_text().splitlines() == [f"environment={expected[0]}", f"file={expected[1]}"]


@pytest.mark.parametrize(
    ("event", "guard", "current", "ok"),
    [
        ("push", False, "newer", True),
        ("push", True, "first", True),
        ("push", True, "newer", False),
        ("workflow_dispatch", True, "at-dispatch", True),
        ("workflow_dispatch", True, "newer", False),
    ],
)
def test_guarded_target_checks_the_current_compose_after_the_wait(tmp_path, event, guard, current, ok):
    # A rerun may have waited for approval while a newer release went live. Exercise the actual fetch step.
    script = textwrap.dedent("\n".join(_run_block_lines(DEPLOY, "deploy")))
    fake = """gh() {
        case "${4}" in
            "repos/org/repo/contents/compose.second.yml?ref=123") echo first ;;
            "repos/org/repo/contents/compose.second.yml?ref=456") echo at-dispatch ;;
            "repos/org/repo/contents/compose.second.yml?ref=main") echo "$CURRENT" ;;
            *) exit 2 ;;
        esac
    }
    """
    result = subprocess.run(
        ["bash", "-ec", fake + script],
        env={
            "FILE": "compose.second.yml",
            "CURRENT": current,
            "GITHUB_EVENT_NAME": event,
            "GITHUB_SHA": "456",
            "EXPECTED_IMAGE": "ghcr.io/example/second" if guard else "",
            "REPOSITORY": "org/repo",
            "RELEASE_SHA": "123",
            "RUNNER_TEMP": str(tmp_path),
        },
        check=False,
    )
    assert (result.returncode == 0) is ok
    assert (tmp_path / "compose.yml").read_text() == "first\n"
