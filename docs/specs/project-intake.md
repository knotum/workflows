# Project intake

[The triage workflow](../../.github/workflows/triage.yml) puts issues and pull requests on the
[shared project](https://github.com/orgs/knotum/projects/1). The [contributor workflow](https://github.com/knotum/.github/blob/main/docs/workflow.md)
defines when work starts. Intake does not set status, priority or effort,
and it leaves a new issue unassigned until the maintainer plans it: GitHub moves an assigned issue to _Todo_.

## Platform contract

Use the [caller and configuration](../../README.md#calling-triageyml) in each participating repository.
The caller listens for opened, reopened and closed issues and pull requests. It grants the two write
permissions needed for issue and PR operations and inherits the App credentials. The caller supplies
`PROJECT_MODULE`, matching a single-select option in the project's **Module** field.

| Job | When | Observable result |
| --- | --- | --- |
| `board` | All supported events | Add the item or reuse it. Fill an empty Module without replacing a manual choice. |
| `assign-author` | PR opened or reopened, unless a bot is the author | Assign the author only when eligible and nobody is assigned. |
| `issue-type` | Issue closed | Read the current issue type. If missing, ask once using a marker in the comment. |

On closure, the board job replaces the planned **Iteration** with the iteration covering the run date in
Europe/Berlin. The start date is inclusive and the end date exclusive. If no iteration covers that date,
the job leaves the field unchanged and emits a notice. Reopening does not clear an iteration.

## Permissions and recovery

- The App must be installed for the caller with organization project access. The board job requests
  project write access and issue and PR read access. The other jobs use the caller's repository permissions.
- The caller contains no custom steps. The shared workflow never checks out contributor code. Event values
  reach scripts through environment variables. Fork PRs do not receive the App credentials.
- Missing or unmatched module configuration fails the board job. An ineligible author is skipped.
  A repeated event can fill missing data without duplicating an item, replacing an assignee or repeating
  the type reminder.

See the [workflow tests](../../tests/test_workflows.py). The
[original API decision record](https://github.com/knotum/api/blob/main/docs/specs/project-intake.md#decided-defaults)
keeps the rollout history, verified behaviour and outstanding adoption work.
