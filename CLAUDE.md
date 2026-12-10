# CLAUDE.md

Anchor for AI assistants and quick onboarding. What the workflows do and how they are called is in the
[`README`](README.md); the *why* lives in knotum/api's specs
([`release-flow.md`](https://github.com/knotum/api/blob/main/docs/specs/release-flow.md),
[`project-intake.md`](https://github.com/knotum/api/blob/main/docs/specs/project-intake.md),
[`workflow.md`](https://github.com/knotum/api/blob/main/docs/process/workflow.md)).

## Commands

- `just check` - actionlint, shellcheck, ruff, tests. **Keep green before every commit.**
- `just test` - only the tests.
- `just release X.Y.Z` - tag `main` and move the major tag. This rolls the change out to every calling repo;
  Leon runs it, not an agent.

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

- **Write everything in English.** Conventional commits; merge with `gh pr merge <n> --squash --delete-branch --auto`.
- PR bodies follow the pull request template; what is meant for the maintainer goes into the chat handoff, not the PR.
- **Every change here reaches three repos** once `v1` moves. A shared workflow's inputs, the variables and
  secrets it reads, and its job names are an interface: changing one of them is a new major (README, *Versions*).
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
