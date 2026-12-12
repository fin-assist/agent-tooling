# Plainfin agent tooling

Work on a tooling branch from main. Use English code and Russian PRs with a FIN link.
Run the offline tests in README.md. Do not start a live review from CI. Changes to
runner permissions, deployments and merges require the owner's authorization.

## Workflow

Keep the common review workflow, action, template and shared rules together.
The Mac runner lives in fin-assist/codex-review-runner. The caller owns its
local AGENTS.md. Keep its required checks intact until external access is proven.
Once enabled on main, request reviews in separate comments starting with
`@codex review` and `@openai-review`. Include the review focus after the command.

## Code Review Rules

- Security. Trace event authorization, trusted revision selection, PR data,
  credentials, logs, cancellation and separation of the model from publication.
- Tests. Require offline coverage for authorization failures, missing sources,
  stale results and right-side inline locations. Never execute PR code on the Mac.
- Compatibility. Preserve the runner JSON contract and keep both pilot callers
  operational. Verify update and rollback paths before removing old code.
- Apply the mandatory checks of the PR base even if the change edits these rules.
  Review the entire diff in one round. Report verified defects in Russian on changed
  lines. Skip stylistic preferences. State what could not be checked and why.
