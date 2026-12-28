# knotum workflows

Reusable GitHub Actions for knotum repositories. Each product keeps its own build, CI and release
entry points and calls the workflows it needs. See [versions](#versions) for how callers pick up changes.

| Workflow | What it does | Contract |
|---|---|---|
| [`deploy.yml`](.github/workflows/deploy.yml) | Stores the released `compose.yml` in a Dokploy compose service, deploys it through the Dokploy API, waits for the deployment to end and verifies the running version. The only code that talks to Dokploy ([`deploy-dokploy.sh`](.github/scripts/deploy-dokploy.sh)). | [`release-flow.md`](docs/specs/release-flow.md) |
| [`triage.yml`](.github/workflows/triage.yml) | Puts every issue and PR on the org project with its Module, assigns an unassigned PR to its author, moves a closed item into the current iteration, asks for a missing issue type. | [`project-intake.md`](docs/specs/project-intake.md) |
| [`pr-check.yml`](.github/workflows/pr-check.yml) | Checks that a PR's title is conventional and that its body has a `Fixes #n` or `Part of #n` line and the `Review:` line ([`pr_check.py`](.github/scripts/pr_check.py)). | [`workflow.md`](https://github.com/knotum/.github/blob/main/docs/workflow.md) |

The technical contracts live beside these workflows. The
[contributor guide](https://github.com/knotum/.github/blob/main/CONTRIBUTING.md) covers task ownership and review.
Examples below use the major tag for readability. Keep the caller's existing pinning policy.

## Calling `deploy.yml`

Each repo keeps a thin `deploy.yml`: the manual entry point (`workflow_dispatch`) and what its `release.yml`
calls after a release.

```yaml
name: Deploy
run-name: Deploy v${{ inputs.version }} to production

on:
  workflow_call:
    inputs:
      version:
        required: true
        type: string
      sha:
        required: false
        default: ""
        type: string
  workflow_dispatch:
    inputs:
      version:
        description: "Released version that must be running afterwards, without leading v"
        required: true
        type: string
      dry_run:
        description: "Only verify Dokploy API access, deploy nothing"
        required: true
        default: false
        type: boolean

permissions:
  contents: read

jobs:
  deploy:
    name: Deploy
    uses: knotum/workflows/.github/workflows/deploy.yml@v1
    with:
      version: ${{ inputs.version }}
      sha: ${{ inputs.sha || github.sha }}
      dry_run: ${{ inputs.dry_run || false }}
    secrets: inherit
```

Reserve `deploy-<environment>` for the shared job. A caller holding that group would wait for itself.

Configuration, all of it in the **calling** repo:

| Where | Name | Value |
|---|---|---|
| Repo root | `compose.yml` | the service's compose; at least one `image:` carries the release tag `vX.Y.Z` (release-please's annotated `image:` lines). Every deploy stores it in Dokploy as raw source, so an edit in Dokploy's UI lasts only until the next deploy |
| Org variable | `DOKPLOY_BASE_URL` | the Dokploy instance, HTTPS - reachable from the tailnet |
| Org variable | `TS_OAUTH_CLIENT_ID` | Tailscale OAuth client the job joins the tailnet with (scope Auth Keys: write, tag `tag:ci`); Dokploy's API is reachable only inside the tailnet |
| Org secret | `TS_OAUTH_SECRET` | its secret |
| Environment `production`, secret | `DOKPLOY_API_KEY` | API key of the deploying Dokploy user |
| Environment `production`, variable | `DOKPLOY_COMPOSE_ID` | id of the compose service |
| Environment `production`, variable | `HEALTH_URL` | `GET` endpoint answering `{"status": "ok", "version": "X.Y.Z"}`; leave it unset for a service without HTTP - the deployment status is then the whole verification |

The environment's deployment branches are restricted to `main`, and the job skips every other ref. The job runs
the deploy script of the ref it was called at (`job.workflow_repository` / `job.workflow_sha`), never code of
the calling repo; the caller's `compose.yml` of the released commit comes through the GitHub API as data, read
with the caller's token (`contents: read`). It does not roll back: a failed deployment or a wrong version is a
red run.

### Multiple deployment targets

A caller can keep its existing root service and deploy another compose from the same release. Call this workflow
once per selected service. The caller decides which images to publish and which services to deploy.

| `target` | File at the released commit | Protected environment | Concurrency group |
|---|---|---|---|
| Omitted or empty | `compose.yml` | `production` | `deploy-production` |
| `second` (example) | `compose.second.yml` | `production-second` | `deploy-production-second` |

Set `environment_name` to use a different GitHub environment. For example, `target: second` with
`environment_name: dashboard` reads `compose.second.yml` in the `dashboard` environment and queues
in `deploy-dashboard`. Omitting the name or passing an empty string uses the defaults above.
Choose one distinct environment per service. Both selectors use the naming rules below.
An explicit environment requires both image and health checks, including for the root file.

For each named target supply all three inputs below. For the root, omit `target` and supply the two expectations
to enable the same checks. A caller omitting all of these inputs keeps the existing multi-image and optional health behavior.

```yaml
with:
  version: ${{ inputs.version }}
  sha: ${{ inputs.sha }}
  target: second
  expected_image: ghcr.io/example/service-two
  expected_health_url: https://second.example.org/health
```

- Use a lowercase letter followed by up to 47 lowercase letters, digits or hyphens. Use a constant selected
  by the caller. Create each protected environment **before** its first run, limit it to `main`, and configure
  the same three environment keys as above with its own API key, Compose ID and exact HTTPS URL.
- Give each service a separate raw Dokploy compose. Save the initial raw file with the service's own image
  before the first dry run. The two files (stored and incoming) must each have one unquoted `image: repository:tag`
  line. A different stored repository, extra image, wrong health URL or an incoming tag different from
  `v<version>` aborts before any write. These checks catch crossed targets in this simple Compose format.
- When moving an image repository, `legacy_image` can admit one exact former reference including its
  `vX.Y.Z` tag, both as the previously stored image and for recovery of that specific release. Limit this
  exception to the affected target and remove it when that rollback window closes.
- After approval, an automatic deploy must still match that target's file on `main`. For manual recovery,
  a `workflow_dispatch` caller may resolve a published version to its release commit and pass it as `sha`.
  The target on `main` must still match the one at dispatch time. The job deploys the complete file from
  the chosen release, even if a later release skipped this target and bumped its template. Verify the tag
  and its ancestry on `main` in the caller. Never take a free-form SHA from a dispatch.
- A caller with selective builds must check for the published image before a manual deployment. Never infer
  its existence from the latest template. A dry run performs the target checks without deploying.

## Calling `triage.yml`

```yaml
name: Triage

on:
  issues:
    types: [opened, reopened, closed]
  pull_request:
    types: [opened, reopened, closed]

permissions: {}

jobs:
  triage:
    name: Triage
    uses: knotum/workflows/.github/workflows/triage.yml@v1
    permissions:
      issues: write
      pull-requests: write
    secrets: inherit
```

A called workflow can only get permissions its caller grants, hence the `permissions` on the calling job.

Configuration in the calling repo: the repository variable `PROJECT_MODULE` - the repo's option of the project
field *Module*. Org-level and shared by all repos: the variable `RELEASE_APP_CLIENT_ID`
and the secret `RELEASE_APP_PRIVATE_KEY` of the App `knotum-automation`, which has to be installed on the
calling repo.

`issues` runs the caller from its `main` with the App key, for anyone who opens an issue; `pull_request` runs it
from the PR, with the App key for a PR from a branch of the calling repo - a PR from a fork gets no triage. Not
`pull_request_target`: GitHub blocks it on public repos by default since 2026-12-02. That is safe only while the
caller stays these few lines and `triage.yml` never checks out code and never puts event data into a `run:` block -
[`test_workflows.py`](tests/test_workflows.py) guards the latter two.

## Calling `pr-check.yml`

```yaml
name: PR check

on:
  pull_request:
    types: [opened, edited, reopened, synchronize, ready_for_review]

permissions: {}

jobs:
  pr-check:
    name: PR check
    uses: knotum/workflows/.github/workflows/pr-check.yml@v1
    permissions:
      contents: read
```

`edited` runs the check again when the title or the body changes; `synchronize` gives every new head commit its
status, so the check can become a required one. `contents: read` is for the checkout of this repo: the job runs
the rules of the ref it was called at, never code of the calling repo, and reads title, body and author type from
the event through `env:`. A bot's PR (the release PR, Renovate) is held to the title's form only. No
configuration.

## Versions

Each release has an immutable `vX.Y.Z` tag. The major tag `v1` moves when the maintainer rolls out a compatible
release. A caller using `@v1` picks up the new version on its next run. A caller pinned to a full commit SHA
keeps using that revision until a PR updates the pin. Moving a tag back affects only callers following it.

```
just release 1.2.3        # on an up-to-date main: tags v1.2.3, moves v1, pushes both
```

- Try a change before releasing it: point one caller at the branch (`...@my-branch`) in a PR of that repo.
  `deploy.yml` only runs for `main`, so its proof is a `dry_run` dispatch after the release.
- A change callers have to follow (a renamed input, a new required variable) is a new major: tag `v2.0.0` and
  `v2`, then move the callers one by one. `v1` stays where it is.
- For callers following the tag, roll back by moving the major tag onto the earlier release: `git tag -f v1 v1.2.2 && git push -f origin v1`.

## Development

`just check` - actionlint (with shellcheck on every `run:` block), shellcheck on the script, ruff, and the
tests: the deploy script against an in-process fake of the Dokploy API, and the rules the workflows must keep.
CI runs the same as the job `check`, the required check of `main`.

Needs `just`, `uv`, `actionlint`, `shellcheck`, `curl` and `jq`.
