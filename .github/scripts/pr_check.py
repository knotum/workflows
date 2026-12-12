"""Check a pull request's title and body against the organisation's pull request template.

Called by ``pr-check.yml`` with the event data in the environment, never as arguments: ``TITLE``, ``BODY`` and
``AUTHOR_TYPE`` (the event's ``user.type``). Prints one ``::error::`` annotation per broken rule and exits 1;
exits 0 when every rule holds. The rules and their reasons: knotum/api, ``docs/process/workflow.md``.

Runs on the runner's ``python3``, standard library only.
"""

from __future__ import annotations

import os
import re
import sys

# The title becomes the squash commit on main, and GitHub appends " (#123)": 72 keeps the line under 80.
MAX_TITLE = 72
TYPES = ("build", "chore", "ci", "docs", "feat", "fix", "perf", "refactor", "revert", "style", "test")
TITLE = re.compile(r"^(?:" + "|".join(TYPES) + r")(?:\([\w./,-]+\))?!?: \S")
# The template's guidance sits in HTML comments, and it names both lines: only what is outside them counts.
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
# A line of its own, optionally a list item; `[ \t]`, not `\s`, so that the match never runs across lines.
ISSUE_LINE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?(?:Fixes|Part of) (?:[\w.-]+/[\w.-]+)?#\d+\b", re.I | re.M)
# "Review: deep | evidence" is the template's placeholder, not a choice.
REVIEW_LINE = re.compile(r"\bReview: (?:deep|evidence)\b(?!\s*\|)")


def problems(title: str, body: str, *, bot: bool) -> list[str]:
    """Every rule the pull request breaks. A bot's PR (the release PR, Renovate) is held to the title's form only."""
    found = []
    if not TITLE.match(title):
        found.append(
            "The title is not a conventional commit subject: `type(scope): subject`, with a type out of "
            + ", ".join(TYPES)
            + "."
        )
    elif title.rstrip().endswith("."):
        found.append("The title ends with a period.")
    if bot:
        return found

    if len(title) > MAX_TITLE:
        found.append(f"The title has {len(title)} characters; at most {MAX_TITLE}.")
    text = COMMENT.sub("", body)
    if not ISSUE_LINE.search(text):
        found.append(
            'The body has no line "Fixes #n" or "Part of #n" outside a comment; another repo: "Fixes knotum/<repo>#n".'
        )
    if not REVIEW_LINE.search(text):
        found.append('The body does not state "Review: deep" or "Review: evidence" outside a comment.')
    return found


def main() -> int:
    found = problems(
        os.environ.get("TITLE", ""),
        os.environ.get("BODY", ""),
        bot=os.environ.get("AUTHOR_TYPE", "") == "Bot",
    )
    for problem in found:
        print(f"::error title=PR check::{problem}")
    if not found:
        print("Title, issue line and review line are in order.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
