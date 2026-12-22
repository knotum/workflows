# CLAUDE.md

See [the README](README.md) for callers and [release](docs/specs/release-flow.md) and
[project intake](docs/specs/project-intake.md) for the shared contracts. Follow the
[contributor workflow](https://github.com/knotum/.github/blob/main/docs/workflow.md) for task assignment and review.

## Commands

- `just check` - actionlint, shellcheck, ruff, tests. **Keep green before every commit.**
- `just test` - only the tests.
- Only the maintainer releases a version and moves the major tag. See [Versions](README.md#versions).

## Layout

```
.github/workflows/   deploy.yml, triage.yml, pr-check.yml (shared, `workflow_call` only),
                     ci.yml (this repo's own, job `check`)
.github/scripts/     deploy-dokploy.sh (the only code that talks to Dokploy), pr_check.py (the PR check's rules)
.github/actionlint.yaml   ignores `job.workflow_*`, which actionlint does not know yet
tests/               test_deploy_dokploy.py (the script against a fake Dokploy), test_pr_check.py (the PR check's rules),
                     test_workflows.py (the rules below)
```

## Conventions

- Write in English and use Conventional Commits. Only the maintainer marks PRs ready for review and
  squash-merges them.
- Use the shared PR template. Follow the [handoff rule](https://github.com/knotum/.github/blob/main/docs/agent-work.md#handoff)
  only when unfinished work changes hands and the next contributor lacks context.
- Keep AI attribution and co-author trailers out of commits. Record models, roles and work only under
  _AI Contributions_ in the PR body. Write "Unknown" for a model you cannot verify.
- Use `Review: deep` for changes to a workflow or script that handles secrets, permissions or deployment. A session
  that did not write the change reviews it first. Otherwise use `Review: evidence` with a short self-review.
- Workflow inputs, required variables and secrets, and job names form the caller interface.
  Incompatible changes require a new major version.
- **Nothing repo-specific in a shared workflow.** What differs between the repos is configuration of the
  calling repo (`vars`, the `production` environment), never a line in a file here.
- **Pin every action by full SHA with a version comment**; Renovate keeps them current.
- **`triage.yml` never checks out code and never puts `${{ ... }}` into a `run:` block** - its callers run on
  `issues` and `pull_request` with the App key. Event data reaches a script through `env:` only.
- **`deploy.yml` checks out this repo at its own ref and nothing else** - the caller's `compose.yml` comes through
  the API as data - and keeps its concurrency group on the job. `pr-check.yml` too checks out this repo at its own
  ref and nothing else. Never print or echo secrets; the Dokploy API key goes through a curl config file.
- **No rollback, digest pinning, attestations or notifications** - non-goals of the release flow, not omissions.
- A shared workflow only has the `workflow_call` trigger; it cannot be tried in this repo. The tests are the
  safety net, a `dry_run` dispatch of a caller's `deploy.yml` is the live proof.
