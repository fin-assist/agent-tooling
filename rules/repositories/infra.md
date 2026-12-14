<!-- GitHub repository 1428794655 at 0c9d3c37c25dfade2d81fba2b73a0af69401c547 -->
# Instructions for code agents

## Critical rule: preserve production

> **Deleting production infrastructure requires separate, explicit authorization from the owner.**

Keep production infrastructure after completing tasks, acceptance checks and subsequent delivery stages.
Permission to create infrastructure, deploy, merge a PR or work autonomously does not authorize deletion.
Terraform replacements that include a `delete` action require the same authorization, even during `apply`.
Use `terraform/prod-state/apply-plan` to check and apply the actual saved plan. The travel-mode
CLI verifies and applies its own plan as described in [the travel runbook](terraform/prod/README.md#режим-поездки).
Existing explicit permission remains valid for the specified
resources and operation; do not ask again within that approved scope.

Do not bypass this rule by disabling deletion protection, using direct `yc`/API calls, weakening plan checks or
invoking cleanup scripts, including those for temporary environments.
Authorized restarts and workload rollouts that preserve production infrastructure remain normal operations.
An explicit travel-mode `off` command authorizes removal of that temporary SSH rule, not its security group,
VMs or other infrastructure.

Infrastructure of «Понятные финансы». Read README.md and stage/README.md before changes.
Current scope includes the FIN-149 single-host systemd stage and permanent production infrastructure. For production, read docs/prod/README.md. Use synthetic data for infrastructure tests.
Sources: service repositories' deploy/systemd and docs/config.md, contracts docs, Confluence architecture.
Keep stage/README.md current. Never commit credentials, private keys, signed user tokens or real statement data.
Run affected Python tests with a process timeout. Real nginx/systemd checks run on Linux CI; missing checks are not success.
No deploy, data deletion, version tags, branch-protection changes or merge without the owner's explicit command.

## Workflow

[Local tests and reviewers](../shared.md#local-tests-and-reviewers)

Branch tooling/… or fix/… from main, PR to main. PR text is Russian, references FIN task.
Review Security and Tests separately.

Review scope for both commands (repository skill selection applies to GitHub Codex only):

```text
Проведите ревью по Code Review Rules в AGENTS.md, включая существующие обязательные проходы.
  Для GitHub Codex перед содержательной проверкой выберите минимальный набор навыков из docs/review-skills/README.md.
  Для GitHub Codex прочитайте выбранные SKILL.md из текущего коммита PR. Для OpenAI Review используйте навыки на Mac.
  В сводке укажите названия применённых навыков, если применяли их; отсутствие навыка не отменяет обязательных проходов.
Замечания — на русском, inline на изменённых строках.
Не придирайтесь к стилю и выбору имён. Замечания к формулировкам в документации
и комментариях оставляйте, только если они неверно или неоднозначно описывают
поведение системы.
```

<!-- local-only -->

## Code Review Rules

Skip style nits and personal naming preferences. Comment on wording in docs
and code comments only when it misrepresents behavior or makes it ambiguous.

Go constant placement is not applicable to this repository's current non-Go code.

[Review skill selection](../shared.md#review-skill-selection)

[Mandatory review safeguards](../shared.md#mandatory-review-safeguards)

### Existing mandatory review passes

Report verified problems inline in Russian. Security: provenance of binaries, no secrets in repo/logs,
loopback listeners, trusted proxy IP, TLS, safe filesystem paths and bounded commands, fail-closed deployment.
Tests: main path and refusals, checksum/source validation, migration-before-restart, health failure and rollback.
Do not equate prepared config with deployed stage. Financial behaviour belongs in service code.

## Production infrastructure

Terraform manages production cloud resources and Kustomize defines Kubernetes resources for Argo CD. Keep production state, resources and automation separate from temporary environments. Production CI validates without cloud credentials or deploy steps. Keep secret material out of Git and Terraform state. Put Git-managed secrets in SealedSecret resources and keep a separately protected copy of the sealing key for recovery. Scope RBAC and NetworkPolicy to each component and target A/B for application and platform workloads.

Keep production GitOps pruning disabled and data volumes on Retain.

## Stage deployment automation

FIN-410: `.github/workflows/stage-deploy.yml` is manual/main-only and uses the `stage` Environment.
`scripts/stage_action.py` fetches the complete pinned set and sends only data to the preinstalled
`scripts/stage_remote.py` forced SSH command. The endpoint holds the same lock as manual stage.py
for the entire set, verifies unselected installed identities, and persists a sanitized report.
Keep the protocol and preinstalled implementation hashes aligned; never deploy or configure secrets
as a side effect of testing the workflow. See stage/README.md for activation and uncertain SSH outcomes.

FIN-540: `stage-service.yml` authenticates the source service workflow and handles one service
(or the assistant/fake-llm pair) using the existing stage Environment and SSH endpoint.
Protocol 2 reuses verified CI binaries and the same host lock. Keep the durable working-release
history, migration compatibility check and MainPID executable checks together in stage_release.py.

## Optional Claude workflow

FIN-412: `.github/workflows/claude.yml` handles intentional mentions in PR comments/reviews.
A read-only, no-checkout job queries the live PR and permits the write-enabled job only for open
same-repository PRs. Standalone issues and fork PRs must not reach that job. Keep Claude's normal
write-access actor checks enabled; do not enable arbitrary bots or non-write collaborators.
The project configuration is Claude Opus 5.5 with high effort and the inline-comment tool enabled.
Review Security and Tests separately and report verified findings inline in Russian.
Activation requires the Claude GitHub App and an accessible `CLAUDE_CODE_OAUTH_TOKEN` secret.
This manual integration is outside the standard review pair. Review jobs never reference the stage Environment or receive its deploy credentials.

## Renovate policy (FIN-447)

`docs/renovate-policy.md` describes the shared FIN-211 controller, own config-only presets and activation.
FIN-746: `.github/renovate-policy.json` uses `ciChecks: []` with both required policy checks.
Run `stage.yml` only on push to main. Its successful result is required for production workflow
pin updates. Keep the manual `stage-deploy.yml` and its credentials separate.
Production CI publishes `prod` separately. [FIN-679](https://finassist.youtrack.cloud/issue/FIN-679)
uses an organization workflow ruleset pinned to a reviewed main commit. GitHub enforces the
workflow on merge. Keep the `prod` job out of classic required status checks and `requiredChecks`.
`requireProductionRuleset` makes the controller wait for the active rule. Keep concurrency in
the ordinary `prod-pr.yml` caller so PR workflows cannot cancel the pinned `prod.yml` run.
The ruleset workflow restores the approved validation files at its workflow SHA before heavy jobs
run. Keep `scripts/prod-ci-harness.py` current when a production check adds a verifier or fixture.
Production manifests and application code are tested at the PR merge SHA.
Only the ordinary PR workflow can skip its k3d job when GitHub reports the configured ruleset as
active on `main`, the PR merge commit has the same check files as the pin, and the latest attempt
of the latest matching required run includes a queued, running, or successful k3d job. Use the PR
base code for the decision.
Pin updates require owner approval of the exact SHA in a main-only environment. Keep planning
read-only. Before writing, recheck approval, main CI and ruleset identity. Preserve mode and scope.
The controller checks exact-lowercase activation before entering the privileged Environment and executes
only trusted main code. Signed Renovate metadata, current SHA/run/attempt, selected target and strict
owner-only protections are mandatory; no manual merge or bypass masquerades as automation.
Keep lifecycle/CLI/gate tests and all three shared real pinned-runtime fixtures; run them with process timeouts.
Bootstrap, branch protection, secret scope and activation remain separate owner operations.
Only the verified and separately activated FIN-211 controller may merge eligible dependency PRs;
ordinary PRs and release PRs still require the owner's explicit merge command.

## Shared Renovate source (FIN-648)

Controller code and regressions follow protected `fin-assist/go-ci/main`. Keep shared Actions refs on
`refs/heads/main`. Local checks use the verified bootstrap. The controller reads consumer configuration
as data and runs only the shared go-ci action in the main-only Environment. Never restore a local
executable controller or run consumer code with its write token.
