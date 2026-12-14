<!-- GitHub repository 1493940915 at 5f9d8a71772a7b0967940a4fb04f9fd721287a2a -->
# Plainfin local Codex runner

Work from main on a tooling branch. Use English code and Russian PRs with a FIN link.
For installation changes verify the local commit in a temporary HOME.
Do not start a live review as part of CI. Never merge without the owner's instruction.

## Workflow

[Local tests and reviewers](../shared.md#local-tests-and-reviewers)

## Code Review Rules

Apply the [shared review policy](../AGENTS.md) and all linked sections of this profile.

- Security. Check isolation of the model, credential and log boundaries, trusted local
  skills, cancellation and fail-closed behavior on invalid input. Never run PR code on the Mac.
- Tests. Check login, configuration changes, CLI failures, exact prompt transfer, schema
  validation and process cleanup. Use synthetic data and a stand-in CLI.
- Compatibility. Preserve JSON stdin/stdout, local configuration and offline rollback.
  The caller owns review policy and publishing. The runner must not fetch PRs or select skills.
- Report actionable changes in Russian on changed lines. Skip style and naming preferences.
