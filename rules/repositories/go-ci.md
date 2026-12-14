<!-- GitHub repository 1436974551 at 6527faaa29beb99ad8194357508ea42a31a19706 -->
# FinAssist shared Go CI

This repository owns reusable Go CI, lint profiles and their regression tests. It is infrastructure, not a service template or a Go library. Consumers retain their own module identity, test suites and coverage policies.

## Workflow

[Local tests and reviewers](../shared.md#local-tests-and-reviewers)

- Work on a tooling branch from main; PRs target main and reference their FIN issue.
- Commit messages and code/comments are English; PR title/body and review findings are Russian.
- Read README and docs/shared-go-ci.md before changing policy.
- Every test/process must have a real timeout. Never run UI tests or create tags.
- FIN-516 Go consumers track protected go-ci main. Preserve SHA identity per CI attempt and matching
  prepared inputs. FIN-648 moves contracts and infra to the same protected branch. Preserve immutable
  pins and grouped Renovate updates for remaining pinned callers.
- FIN-524 relay callers are limited to the six service profiles; libraries keep their existing workflows.
  Preserve bank-bff without migrations, its separate Qase 90 context and sequential Go suites.
  Relayed callers must not retain source private-input producers, binary uploads or production publishers.
- FIN-540 stage callers use `shared-stage.yml` from the five systemd-stage service repositories.
  Forward the manual run identity only from protected main. Infra authenticates the request and owns
  artifact selection, SSH and the report. Keep the stage dispatch credential in the main-only
  `stage-request` Environment, separate from production.
- Ordinary source PRs require owner authorization to merge. Do not change protections or secrets.
- Include Security and Tests in both requests. After a pushed fix, reply/resolve findings and request both immediately without waiting for CI.
- FIN-456 owns one shared Renovate controller/regression suite in `common/renovate/`; `.github/renovate-policy.json`,
  `renovate-base.json` remain caller data. See `docs/shared-renovate.md` and `docs/renovate-policy.md`. Run affected policy tests with a process timeout.
  `shared-source` remains required alongside both policy checks. Go compiler/toolchain updates, including
  mixed PRs and `uses-with` Go versions, are manual. Bootstrap, protections and activation are separate
  owner operations; disabled controller code must not read credentials, files or GitHub APIs.

Review scope for both commands (repository skill selection applies to GitHub Codex only):

```text
Проведите ревью по Code Review Rules в AGENTS.md, включая Security, Tests, Compatibility и другие обязательные проходы.
  Для GitHub Codex перед содержательной проверкой выберите минимальный набор навыков из https://github.com/fin-assist/agent-tooling/blob/main/skills/repositories.md.
  Для GitHub Codex прочитайте выбранные SKILL.md из той же ревизии agent-tooling. Для OpenAI Review используйте навыки на Mac.
  В сводке укажите названия применённых навыков, если применяли их; отсутствие навыка не отменяет обязательных проходов.
Замечания — на русском, inline на изменённых строках.
Не придирайтесь к стилю и выбору имён. Замечания к формулировкам в документации
и комментариях оставляйте, только если они неверно или неоднозначно описывают
поведение системы.
```

## Code Review Rules

Apply the [shared review policy](../AGENTS.md) and all linked sections of this profile.

Skip style nits and personal naming preferences. Comment on wording in docs
and code comments only when it misrepresents behavior or makes it ambiguous.

Go constant placement is not applicable to this repository's current non-Go code.

[Review skill selection](../shared.md#review-skill-selection)

[Mandatory review safeguards](../shared.md#mandatory-review-safeguards)

### Security

Check PR/fork permissions, checkout credentials, secret gating to trusted pushes and preparation jobs, and the read-only live-origin gate before write-enabled review. Trusted preparation reads PR manifests as data and publishes artifacts only within the verified consumer access boundary. Preserve bounded Git operations, fixed source URL, raw cache integrity, fail-closed directory scans and local override restrictions. Treat a SHA as byte identity, not proof of authorship or ancestry main. Never execute PR code with write tokens.

### Tests

Map each changed behavior to an executable scenario. Cover valid profiles and invalid revisions/manifests, malicious cache state, local/pinned source parity, failure/skipped/cancelled gates, migration immutability, image provenance and service-specific smoke behavior. Use real local Git/filesystem fixtures where they prove the boundary. Test actual linter acceptance/rejection and reusable workflow syntax. Consumer full CI must preserve PG18/race and independent unit/integration/API coverage thresholds and the exact original library-template N/A exception.

### Compatibility

This source supports all consumers listed in docs/shared-go-ci.md and both service/library profiles. Preserve caller repository identity, go.mod toolchain selection, tool versions, artifacts, required check names and documented overrides. Preserve the branch-backed bootstrap interface and legacy fixed-pin compatibility during migration.
