"""The pull request check's rules, run the way ``pr-check.yml`` runs the script."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "pr_check.py"
TITLE = "docs(process): build from task issues"
BODY = "Fixes #12\n\nWhat it is for.\n\n`Review: evidence` `Tests: +0 / -0`"
# The lines of knotum/.github's PULL_REQUEST_TEMPLATE.md that name the issue and the review line, verbatim, as they
# stand before anyone fills them in.
TEMPLATE = """\
Fixes #<!-- the task or bug this PR completes. "Part of #n" instead when the PR leaves its issue open: a spec
     PR (its feature), a PR inside a stack. In another repo: knotum/<repo>#n. -->

**Look at:** <!-- Review: deep only, the one or two places that need attention; drop the line otherwise -->

`Review: deep | evidence` `Tests: +N / −M` `Spec: <file or none>` `Docs: <files or none>`
"""


def _run(title: str, body: str, author_type: str = "User") -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "TITLE": title, "BODY": body, "AUTHOR_TYPE": author_type}
    return subprocess.run([sys.executable, SCRIPT], env=env, capture_output=True, text=True, check=False)


@pytest.mark.parametrize(
    ("title", "body", "author_type", "errors"),
    [
        (TITLE, BODY, "User", []),
        (TITLE, "- Part of knotum/site#5\r\n\r\nReview: deep", "User", []),
        (TITLE, TEMPLATE, "User", ['"Fixes #n" or "Part of #n"', '"Review: deep" or "Review: evidence"']),
        (TITLE, "<!-- Fixes #12 -->\n`Review: evidence`", "User", ['"Fixes #n" or "Part of #n"']),
        (TITLE, "Closes #12\n`Review: evidence`", "User", ['"Fixes #n" or "Part of #n"']),
        ("Update the docs", BODY, "User", ["not a conventional commit subject"]),
        ("ref(db): share one engine", BODY, "User", ["not a conventional commit subject"]),
        ("docs: end the title with a period.", BODY, "User", ["ends with a period"]),
        ("docs: " + "x" * 67, BODY, "User", ["73 characters; at most 72"]),
        ("chore(deps): update dependency some-package to v2.3.4 in the minor-patch group", "", "Bot", []),
        ("Update dependency some-package", "", "Bot", ["not a conventional commit subject"]),
    ],
    ids=[
        "filled-in",
        "part-of-in-another-repo-as-list-item",
        "template-left-as-it-is",
        "issue-line-only-in-a-comment",
        "closes-instead-of-fixes",
        "title-without-type",
        "title-with-unknown-type",
        "title-with-period",
        "title-too-long",
        "bot-without-lines",
        "bot-with-wrong-title",
    ],
)
def test_pull_request_rules(title: str, body: str, author_type: str, errors: list[str]) -> None:
    result = _run(title, body, author_type)
    annotations = [line for line in result.stdout.splitlines() if line.startswith("::error title=PR check::")]

    assert result.returncode == (1 if errors else 0)
    assert len(annotations) == len(errors)
    for annotation, error in zip(annotations, errors, strict=True):
        assert error in annotation
