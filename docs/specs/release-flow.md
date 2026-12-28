# Service release and deployment

This contract applies to services that use [the shared deployment workflow](../../.github/workflows/deploy.yml).
The product owns its build, release and rollback procedures. A repository that uses only project intake
or the PR check does not need a deployment workflow.

## Platform contract

1. **Review.** The product checks changes before the maintainer squash-merges a PR. The conventional
   title becomes the commit subject. A normal push to the default branch does not deploy a service.
2. **Release.** In adopting services, release-please maintains the release PR, version manifest and
   changelog. It updates annotated image tags in the relevant compose files to `vX.Y.Z`. Merging the release
   PR creates the tag and release. The product builds and publishes the image and any product-specific
   artifacts before calling deployment.
3. **Deploy.** The caller exposes the [deployment entry point](../../README.md#calling-deployyml).
   Pass `version` without `v`, the released commit as `sha` when available and an optional `dry_run`.
   An omitted or empty SHA selects the caller's commit. The job runs only on `main`.
4. **Verify.** The [deployment script](../../.github/scripts/deploy-dokploy.sh) waits for a new deployment
   to complete. If a health URL is configured, its JSON must report `status` equal to `ok` and `version`
   equal to the requested version. Without HTTP, the deployment result is the final check.

## Ownership and failure modes

- A product with [named targets](../../README.md#multiple-deployment-targets) can select a subset of its apps
  for a release. The target selects the compose file. An optional `environment_name` sets the GitHub environment
  and its deployment queue independently of the filename. A custom name requires both checks below. Before it
  writes, the job checks that the target on `main` still matches the release (for an explicit manual recovery,
  the dispatch commit), the released and stored raw files each name the expected
  repository (or one explicitly admitted former release) and the environment's HTTPS health URL matches
  the caller's expectation.
  The root can opt in by passing the same two expectations. Deployments to different targets are independent.
- The caller grants read access to contents and supplies the configuration listed in the README. The
  shared job owns the target environment and concurrency group (defaults `production` and `deploy-production`). Reusing the
  same group in a waiting caller can deadlock the run.
- The job checks out its own workflow revision. It reads the caller's compose file as data at the selected
  commit. At least one image must carry the requested version. Keep every service image on its intended tag.
- The job fails before changing anything if the newest Dokploy deployment is still running. This also applies to
  a dry run. Wait for that deployment to end, then rerun the job.
- A dry run compares the stored compose file and checks API access without changing the service. A difference
  is reported. A live deployment stores the released file and reads it back before requesting deployment.
  Editing the stored copy by hand will not survive the next deployment.
- A failed or cancelled deployment, a timeout or a failed health check fails the job. A successful request
  alone does not establish that the released version is running. An out-of-band deployment during polling
  can still interfere with identification of the new deployment.

## Recovery

There is no automatic rollback. Check the failed job and the running version before retrying.
If the release already exists, rerun failed jobs. If a newer release changed the target file, dispatch the
wanted published version through the caller instead. A service rollback must account for the complete compose file,
worker commands and database compatibility. Consult the
product runbook, for example [API rollback](https://github.com/knotum/api#rolling-back).

## Maintenance

Keep workflow inputs, job names, permissions and required configuration compatible within a major version.
See [version selection](../../README.md#versions) and [the deploy tests](../../tests/test_deploy_dokploy.py).
The [original API decision record](https://github.com/knotum/api/blob/main/docs/specs/release-flow.md#decided-defaults)
retains the rationale, rollout history and API-specific requirements.
