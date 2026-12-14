# Plainfin agent tooling

Work on a tooling branch from main. Use English code and Russian PRs with a FIN link.
Use the offline tests in README.md for affected behavior. Do not start a live review from CI. Changes to
runner permissions, deployments and merges require the owner's authorization.

## Workflow

- Before pushing, run locally only the tests that the changes could affect, including callers and downstream
  behavior. Use the existing test commands with package, suite or case filters. If no tests apply, explain why
  in the PR. Report what ran and any gaps. Keep all required CI checks and coverage thresholds unchanged.
- For non-release PRs, request both reviews after the planned changes are pushed. The owner posts two separate
  new PR comments in Russian. Start the first with `@codex review` and the second with `@openai-review`.
  Include the same review scope and current head SHA in each. Never combine commands or repeat them in replies.
  The second command requires the caller on protected `main` and an open same-repository PR. It uses installed
  skills on the Mac. GitHub Codex follows the repository's skill policy. Skip both requests for release PRs.
- Check both results against the current head. Report an unavailable reviewer or a failed run explicitly.
  If OpenAI Review is silent for 15 minutes, report it in the PR and to the owner. Silence is not approval.
- Where present, the Claude workflow is optional. Do not request it as part of routine review.

Keep the common review workflow, action, template and shared rules together.
The Mac runner lives in fin-assist/codex-review-runner. The caller owns its
local AGENTS.md. Keep its required checks intact until external access is proven.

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
