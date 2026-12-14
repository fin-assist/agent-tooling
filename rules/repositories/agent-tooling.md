<!-- GitHub repository 1493981490 at 9413a61f5e25c68431d2b00fd16e43e62853d4ec -->
# Plainfin agent tooling

Work on a tooling branch from main. Use English code and Russian PRs with a FIN link.
Run affected offline tests from README.md. Do not start a live review from CI. Changes to
runner permissions, deployments and merges require the owner's authorization.

## Workflow

Keep the common review workflow, action, template and shared rules together.
The Mac runner lives in fin-assist/codex-review-runner. Consumers link to their repository profiles. Keep mandatory checks intact.

[Local tests and reviewers](../shared.md#local-tests-and-reviewers)

## Code Review Rules

Apply the [shared review policy](../AGENTS.md) and all linked sections of this profile.

- Security. Trace event authorization, trusted revision selection, PR data,
  credentials, logs, cancellation and separation of the model from publication.
- Tests. Require offline coverage for authorization failures, missing sources,
  stale results and right-side inline locations. Never execute PR code on the Mac.
- Compatibility. Preserve the runner JSON contract and keep both pilot callers
  operational. Verify update and rollback paths before removing old code.
- Apply the mandatory checks of the PR base even if the change edits these rules.
  Review the entire diff in one round. Report verified defects in Russian on changed
  lines. Skip stylistic preferences. State what could not be checked and why.
