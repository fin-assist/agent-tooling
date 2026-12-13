# Instructions for code agents

FIN-368 rollout requires revision-capable bank-statement-data and analytics with complete acknowledged vectors for consumed snapshots before BFF/assistant. Legacy snapshots stay unknown until recalculation; empty vectors cannot certify a monthly chart. BFF must understand freshness codes before assistant emits them. Current-version evidence ignores obsolete wall-clock fields.

The common catalog Block.id is optional: actual analytics sends an anonymous heading.
FinancialData accepts it without synthesizing IDs while retaining primitive/state/lock/number guards.

The `assistant` service of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank, operations,
analytics, LLM assistant): questions to Alice AI with function calling, the answer stream, dialogue history, the daily
question limit and the user's time zone (contracts: `docs/api.md` section 7, `docs/grpc-api.md` 7.4). Made from
`fin-assist/go-service-template`. Read by Claude Code (through `CLAUDE.md`) and by Codex. This file is the
orientation map: read it and `README.md` first, then open only what the task touches.

## Keep this file current

[shared/documentation/services.md](../shared/documentation/services.md)

## Where things are decided

[shared/decisions/service-contracts.md](../shared/decisions/service-contracts.md)
- Shared code: Go libraries made from `fin-assist/go-library-template` (FIN-118) — `go-identity`, `go-idempotency`,
  `go-outbox`, `go-tombstone`, `go-postgres`, `go-grpc`, `go-migrate`, `go-worker`. The service imports them at tagged versions and wires them in `internal/app` by the
  «Внедрение» section of their README; versions and compatibility — `docs/releasing.md` of the library template.
  Code that more than one service needs goes into a library (its own FIN issue), not into a copy here.
[shared/decisions/architecture.md](../shared/decisions/architecture.md)

## Repository map

| What | Where |
|---|---|
| Commands `serve`, `migrate`: listeners, shutdown | `cmd/assistant/` (`serve.go`, `migrate.go`) |
| Assembly: identity, pools, server; wiring of adapters, usecases and handlers (`wire()`), the access table (`AccessPolicy()`), migration sources | `internal/app/` (`app.go`, `wire.go`) |
| The whole service in-process for API tests | `internal/app/apitest/` |
| Entities, invariants and cross-layer constants (values only; no pgx, gRPC or generated code) | `internal/domain/` |
| Usecases and the interfaces of repositories and clients they need | `internal/<feature>/` |
| gRPC server, interceptors, access table types, identity and tombstone interfaces | `github.com/fin-assist/go-grpc/server`; rules — `docs/server.md` |
| gRPC handlers (messages ↔ usecases) | `internal/adapter/grpc/<feature>/` |
| Pools, transaction manager, repositories | `internal/adapter/postgres/`; rules — `docs/migrations.md`, «Запросы на pgx» |
| Migration runner and the PostgreSQL for tests | `github.com/fin-assist/go-migrate`, `go-migrate/migratetest`, `internal/testdb/` |
| SQL migrations (embedded) | `migrations/`; rules — `docs/migrations.md` |
| Database schema: entities, keys, rules kept by the code, the queries and indexes they serve | `docs/schema.md`; keys and queries tested in `migrations/schema_test.go` |
| Question acceptance/retry, guarded keys and post-commit launch | `internal/asking/`, `internal/adapter/idempotency/`, `adapter/grpc/account/asking.go`, `adapter/postgres/asking.go` |
| Pure OFF_TOPIC policy and terminal effects; atomic ledger application and post-commit metrics | `internal/domain/`, `internal/asking/`, `generation/ports.go`, `adapter/postgres/off_topic.go`; policy — `docs/generation.md` (FIN-161, FIN-232) |
| Phase-owned original-RPC retry permission; canonical terminal/history cause | `asking.RequestRetryError`, `adapter/idempotency.ContractError`; `adapter/grpc/dialogue/mapper.go` dual-writes `finerr.NewResultStatus` and legacy fields using contracts gen/go v0.6.0; rollout — `docs/server.md` (FIN-225) |
| Embedded model instructions and tool descriptions | `internal/generation/prompts.go`, `prompts/*.yaml`; model selection in `internal/app/wire.go`. Schemas and validation stay in Go. See `docs/generation.md` (FIN-737). |
| Validated tool registry, typed handlers and metric names | `internal/generation/tool_registry.go`, `builtin_tools.go`; assembled once in `internal/app/wire.go` |
| Stateless model/tool cycle, budgets and terminal accounting | `internal/generation/`, `adapter/postgres/generation.go`; policy and remaining work — `docs/generation.md` |
| Server-built chart/rows, trusted navigation and selected LOCKED; provider citation list | `internal/generation/presenter.go`, `citations.go`; `present_result` schema in `builtin_tools.go` |
| Exact foreign-operation text amounts and ISO 4217 decimal metadata | `internal/generation/currency.go`; never divide every currency by 100 or format money through float64 |
| Loopback Responses scenario handler, binary, dev compose overlay and optional stage systemd unit/drop-in; synthetic provider recordings | `internal/fakellm/`, `cmd/fake-llm/`, `compose.fake-llm.yaml`, `docs/fake-llm.md`; FIN-142 |
| Mandatory outbound-copy filtering; supported formats, scoped aliases, local text restoration and limits | `internal/adapter/aistudio/privacy*.go`, `internal/adapter/client/revisions.go`; `docs/model-privacy.md` (FIN-366) |
| AI Studio Responses transport and model port adapter (canonical function correlation uses unique item ID, never the non-unique provider call_id) | `internal/adapter/aistudio/`; protocol/security/HTTP tests — `docs/aistudio.md` |
| Task lifecycle, cross-instance deletion cancellation, expiry/key jobs and metrics | `internal/app/generation_runner.go`, `generation_metrics.go`, `wire.go` |
| Service financial-data adapters; common transport/token source | `internal/adapter/client/`; `github.com/fin-assist/go-grpc/client` |
| Financial-data/consent adapters and transport-independent tool facts | `internal/adapter/client/financial_data.go`, `financial_facts.go`, `consent.go`, `internal/tooldata/`; status — `docs/tools.md` |
| Background jobs | `github.com/fin-assist/go-worker` |
| Configuration: every variable with its default and description | `internal/config/vars.go` (`Vars`); generated tables — `docs/config.md` |
| Request-scoped values (request ID, caller, user, bank-bff hints) | `github.com/fin-assist/go-grpc/reqctx` |
| Logger, metrics endpoint, readiness and service dashboard | `internal/logx/`, `internal/ops/`, `deploy/grafana/assistant.json`; metrics in `docs/server.md` |
| Image, local run, stand | `Dockerfile`, `compose.yaml`, `Makefile`, `deploy/systemd/` |
| CI, lint | `.github/workflows/ci.yml`, `.finassist-ci.json` (shared source and overrides) |
| Service versions, release notes and repeatable GitHub Release | `CHANGELOG.md`, `docs/releasing.md`, `.github/workflows/release.yml`, `scripts/changelog.py` |
| Dependency updates | `renovate.json` |
| PR review by Claude | `.github/workflows/claude.yml` |

Shared infrastructure (FIN-256): go-grpc v0.3.0, go-worker v0.1.2, go-migrate v0.2.1, go-postgres v0.7.0, go-idempotency v0.6.1 and go-http-outcome v0.3.0 are tagged dependencies (FIN-347). One shared reqctx is used by handlers, logging, clients and read routing; business adapters and migration-source order remain service-owned. The operational registry exports unary/streaming gRPC, named SQL and physical PostgreSQL pools, and outgoing AI Studio SSE metrics. The public go-migrate/migratetest harness owns database isolation and up/down/up checks; internal/testdb only selects the test server.

### Implemented account foundation (FIN-220)

`internal/account/` owns daily-limit calculation and versioned settings/deletion use cases;
`internal/adapter/postgres/account.go` stores them; `internal/adapter/grpc/account/` registers GetLimit,
SetUserTimezone and PurgeUserData. `internal/dialogue/` owns history and durable-answer observation, with adapters in `grpc/dialogue/` and
`postgres/dialogue.go`. AskQuestion and RetryAnswer use go-idempotency v0.6.0, primary consent, one atomic
charge/create/key transaction and post-commit generation. A model URI and all three peers enable the model/tool cycle;
without the model new calls return UNAVAILABLE without charge. Primary snapshots are repeatable-read; one application-owned notification connection listens
before subscribers read their first snapshot. Writers notify `assistant_answers` with answer UUID in the same
transaction; deletion notifies `assistant_users` to wake streams and cancel that user's generators on every instance. Sources use the statement-data GetDataVersion
system RPC; a source-bearing read requires the configured peer. FIN-368 stores exact revision sets from all five financial readers (including stale analytics and period navigation) in answer.data_revisions; compare against current primary revisions, never wall timestamps. Missing/legacy proof is unverified; timezone differences have their own code. Persisted JSON null must never become known zero. Only bare version-peer UNAVAILABLE/DEADLINE_EXCEEDED with a live parent degrades to unverified; auth/permission, malformed vectors and parent cancellation fail the whole read. Watch refreshes primary proof on every source-bearing durable update. Financial adapters normalize typed rendering facts separately from the
model JSON; the presenter never decodes a peer protobuf envelope or enum name. Never forward user tokens.
`internal/app/identity.go` maps configuration to go-identity v0.4.0 `NewAssembly` (FIN-324): prod verifies Kubernetes
ServiceAccounts, stage verifies signed key files (`AUTH_STAGE_*`), both verify user JWT from `GetSigningKeys`;
verify is refused in dev, insecure-dev only in dev. FIN-149 permits the model HTTP endpoint on a numeric loopback IP in stage; it does not enable dev authentication or peer dial overrides. Production remains the exact official HTTPS endpoint. The assembly's `Run` is the `identity-keys` worker job; App.Close
releases it after the jobs stop. go-tombstone v0.1.0 is wired in app.go; tombstone and idempotency migration sources
precede the service. Every new user write must call Tombstones.Guard inside the service transaction before row locks;
late system events acknowledge deleted users without effects. Account reads use primary. IANA tzdata is embedded.

### Stack

[shared/repository/analytics-and-assistant.md](../shared/repository/analytics-and-assistant.md)

[shared/build/go-toolchain.md](../shared/build/go-toolchain.md)
[shared/build/docker.md](../shared/build/docker.md)
- `make lint` runs the pinned golangci-lint through `go run`; no separate install.
[shared/build/service-coverage.md](../shared/build/service-coverage.md)
- Every test or lint run gets a timeout (`timeout 600 make test` or the tool's own): a hung run blocks the session.
- A local `serve` for a smoke check: `ENV=dev AUTH_MODE=insecure-dev SERVICE_NAME=assistant DB_PRIMARY_DSN=… make run`;
  `/readyz` on `HTTP_ADDR` requires PostgreSQL and fresh user keys in verify mode, plus fresh Kubernetes keys in prod and drops to 503 at SIGTERM, before `SHUTDOWN_DELAY` (FIN-289).

## Principles

Priorities when they pull apart, in this order:

[shared/principles/priorities.md](../shared/principles/priorities.md)

[shared/principles/services.md](../shared/principles/services.md)

## Writing code

- **Prompt wording (FIN-741).** When the issue or its attachments specify exact prompt text, preserve it
  verbatim, including instructions, tool descriptions and field descriptions. Do not shorten, rephrase,
  translate or supplement it. Make only the edits explicitly authorized by the owner or the issue.
- **LLM responses (FIN-741).** Add or tighten a runtime check on an LLM response only when the current
  YouTrack issue explicitly requires that check. This includes checks on individual parts of a response,
  tool calls and annotations. A review suggestion alone does not authorize a new check. Preserve existing
  checks unless the issue calls for changing them.
[shared/go/repeated-literals.md](../shared/go/repeated-literals.md)

- Code, comments, identifiers, commit messages — English. `docs/*.md`, `README.md`, PR title and description —
  Russian. Comments where the logic is not obvious; a doc comment on every exported identifier.
  Exception: `COMMENT ON TABLE` and `COMMENT ON COLUMN` in migrations are Russian, one for every table and
  column (owner's request, FIN-114; `docs/migrations.md`, «Описания таблиц и столбцов»).
[shared/go/layers.md](../shared/go/layers.md)
- Errors to callers: only `finerr` constructors (`finerr.NotFound()`, `finerr.LimitExceeded(resetsAt)`).
  `status.Error`, `status.New`, `errdetails.ErrorInfo` are forbidden by the linter; an internal refusal is a bare
  code through `bare()` in the server package. A new client reaction needs a new code in `contracts` first. A
  handler may return a `finerr` error wrapped with `%w` or any other error: the interceptor sends the caller the
  unwrapped status or a bare `INTERNAL` (`CANCELLED` / `DEADLINE_EXCEEDED` for context errors) and logs the
  original, so no text of a wrapped error leaves the process (`docs/server.md`, step 10).
[shared/go/identity.md](../shared/go/identity.md)
[shared/go/sql-construction.md](../shared/go/sql-construction.md)
- Database: SQL with parameters only (`$1`), table and column names are constants. A usecase opens the transaction
  with `db.Run`; repositories take `db.Writer(ctx)` / `db.Reader(ctx)`; no calls to other services inside `Run`.
  `postgres.DB` delegates pool lifecycle to `go-postgres v0.7.0` and uses one transaction manager; it never adopts
  another manager's context. `RunMapped` takes an operation-specific mapper from the service adapter for expected
  FK/UNIQUE query and COMMIT errors; the library owns no domain/contract mapping. No such mapping is needed by
  current assistant operations: unknown violations stay internal. Dialogue reads use `RunWith` on primary with
  REPEATABLE READ READ ONLY, joining a same-manager outer transaction with its existing options when present.
  Migrations follow `docs/migrations.md` (two releases for an incompatible change, `CONCURRENTLY` alone in a file).
  The schema holds only primary keys, unique constraints and indexes (partial ones included), foreign keys (with
  their cascades), `NOT NULL` and `DEFAULT`: no `CHECK`, `EXCLUDE`, triggers or stored functions (the owner's
  decision of 19.10.2026); value and state rules live in the service code (`docs/schema.md`, «Инварианты в коде
  сервиса»), and `pg_notify` is called by the code in its own write transaction. A change of the schema updates
  `docs/schema.md` and the tests of its keys and queries in `migrations/schema_test.go` in the same PR.
- Clients of other services: `client.Dial` with `Retry` listing only reads and methods idempotent by construction;
  the context carries the deadline.
[shared/go/service-time.md](../shared/go/service-time.md)
[shared/go/money.md](../shared/go/money.md)

## Tests

[shared/tests/service-scope.md](../shared/tests/service-scope.md)
[shared/tests/service-integration.md](../shared/tests/service-integration.md)
[shared/tests/service-api.md](../shared/tests/service-api.md)

Also:

[shared/tests/service-bug-fixes.md](../shared/tests/service-bug-fixes.md)
- Each of unit, integration and API tests independently covers at least 80% of statements in the whole module
  (`make cover`). Combined coverage is supplementary and never offsets a failing suite. The pinned tool's
  rounding applies: 79.95% is accepted as 80% (FIN-238). This numerical gate does not prove scenario completeness.

## Checks

CI (table in `README.md`): `go mod tidy` clean, `go vet`, three independent `go test -race -count=1` suites with
PostgreSQL 18 and statements thresholds, Python script tests, golangci-lint, image build and migration checks.
The source CI delegates same-repository PR execution and main pushes to the private infra broker.
The existing `go` job is the required aggregate: all collection and threshold steps must succeed. Run `make test`,
`make cover` and `make lint` before pushing. Tests use a process timeout; the collection commands use `-timeout=8m`.

[shared/checks/service-scripts.md](../shared/checks/service-scripts.md)

Name every Go test `TestUnit…`, `TestIntegration…` or `TestAPI…` according to what it actually assembles.
Unit tests use isolated functions and fake declared ports, never a database/network; direct handler calls are unit,
not API. Unit tests may fake declared pgx interfaces to check Go branching and error/result translation; SQL
semantics, transaction effects and locks still require real PostgreSQL integration tests. Integration tests use
PostgreSQL, migrations, real transport clients or background processes. API tests
start the full service and call its public gRPC API with generated clients. A test helper in an API package is still
unit when it only checks metadata; a cleanup job checked through SQL without a public RPC is integration.

Name fuzz targets `FuzzUnit…`, `FuzzIntegration…` or `FuzzAPI…` (the seed corpus runs in that suite). `make test-names`
rejects unclassified Test and Fuzz names and any `Example…` before CI collection (FIN-290): the service has no public
Go API, and an example cannot carry a suite prefix. Collectors select `^(Test|Fuzz)<Suite>`; all existing tests remain selected.
`make collect-unit`, `collect-integration`, `collect-api` produce `unit.out`, `integration.out`, `api.out` and native
Go JSON event logs. Each uses `-race -count=1 -coverpkg=./...`, the same entire module, with no coverage path or
annotation exclusions. Generated production code and executable test infrastructure in `internal/app/apitest`
and `testdb` are included equally. Go excludes `_test.go`; files with no executable statements add no weight.

`make check-unit`, `check-integration`, `check-api` use `go-test-coverage/v2@v2.23.0` with `total: 80` independently.
The tool needs Go 1.27; `go run` downloads that toolchain without changing the service's Go version. Before checking,
The pinned shared `common/scripts/quality.py` requires a passed Test event and reject failed/skipped tests; skipped packages
without tests are permitted. The shared profile guard rejects missing, empty, header-only and zero-statement profiles. With
`CI=true`, unavailable PostgreSQL fails instead of skipping. These guards validate execution, never calculate coverage.

`make cover-unit`, `cover-integration`, `cover-api` collect and check one suite; `make cover` collects all and enforces
all three thresholds. `make cover-combined` asks the tool to merge the existing profiles using its comma-separated
`--profile` option. It is informational. Each suite keeps its reports and profiles in the private
`fin-assist/infra` run, including on a threshold failure. Follow **Private CI** in the relay summary.

## Workflow

[shared/workflow/service-branches.md](../shared/workflow/service-branches.md)
- After the PR is open and all planned changes are pushed, request a review with one PR comment in Russian addressed
  to both reviewers; it starts with `@codex @claude`:

  ```
  @codex @claude проведите ревью этого PR по Code Review Rules в AGENTS.md, включая разделы Security и Tests.
  Замечания — на русском, inline на изменённых строках. Не придирайтесь к формулировкам документации и комментариев:
  замечание по тексту только если он искажает поведение кода. Особое внимание: <что именно и почему>.
  Проверьте, что каждую новую или ужесточённую проверку ответа LLM прямо требует задача.
  Если задача или её вложения задают точный текст промпта, проверьте его дословное сохранение с учётом
  явно разрешённых правок.
  Перед содержательной проверкой выберите минимальный набор навыков из docs/review-skills/README.md,
  прочитайте выбранные файлы SKILL.md из текущего коммита PR и примените подходящие к изменению проверки. В сводке укажите названия
  применённых навыков, если применяли их; отсутствие навыка не отменяет обязательных проходов.
  ```

  - `@claude` — `.github/workflows/claude.yml` (runs from the default branch), Claude Opus 5.5
    (`claude-opus-5-5`, `--effort high`; FIN-212). Needs the Claude GitHub App and the `CLAUDE_CODE_OAUTH_TOKEN` secret.
  - `@codex` — the Codex GitHub integration under the owner's ChatGPT subscription. Its model is chosen by OpenAI
    and cannot be pinned from here; a pinned model would need the OpenAI API with per-token billing, which was
    declined (FIN-103).
<!-- local-only -->
  - Request Claude review only once `.github/workflows/claude.yml` is on `main`: its comment-triggered workflow
    runs from the default branch. Request Codex independently when its GitHub integration is available.
  - Replies in threads and other comments never mention `@codex` or `@claude`: any mention with text starts them
    again.
[shared/workflow/waiting.md](../shared/workflow/waiting.md)
- Address findings in follow-up commits on the same branch, reply in the thread and resolve it, then request a
  review again. Agents never merge a PR; the owner does.

## Code Review Rules

[shared/review/skill-selection.md](../shared/review/skill-selection.md)

[shared/review/postgres-efficiency.md](../shared/review/postgres-efficiency.md)

[shared/review/complexity-and-safeguards.md](../shared/review/complexity-and-safeguards.md)

### Go constants (FIN-421)

[shared/review/constants-go.md](../shared/review/constants-go.md)

### Existing mandatory review passes

[shared/review/service-readers.md](../shared/review/service-readers.md)

### General

- When the issue fixes the wording of a prompt, flag unauthorized differences from the supplied text.
  Do not request editorial changes. If the original is unavailable, state that the wording was not verified.
- Flag new or stricter runtime checks on LLM responses that the linked issue does not explicitly require.
  Do not request such checks as review fixes. Continue to report concrete security risks and gaps in test
  coverage of existing or required behaviour.
- Write all review comments in Russian (summary and inline). Identifiers and quotes stay as they are.
[shared/review/service-findings.md](../shared/review/service-findings.md)

### Security

[shared/review/service-security.md](../shared/review/service-security.md)
[shared/review/secrets.md](../shared/review/secrets.md)
[shared/review/sql.md](../shared/review/sql.md)
- Every external model request, including history, tool output and continuations, passes the mandatory copy filter before reservation/credentials/HTTP. No raw fallback; visible reasoning is filtered, nonempty encrypted context fails closed. Known aliases are restored only in local financial filter.q and streamed/final user-visible output_text. Raw protocol validation and OFF_TOPIC priority remain intact. Engine creates one typed ModelSession per execute; its private deduplicated dictionary survives preflight refusal and history trimming, and concurrent sessions remain isolated. Ambiguous PAN windows reject preflight; only before the guard may Engine discard old pairs and re-filter through the same session. Current/continuation ambiguity remains terminal. Restored formatted PAN has visible quote boundaries to protect adjacent money; local q remains exact. Natural labels are preserved across delta boundaries. The next HTTP copy is filtered again; quoted financial numbers are not text-search fields. See `docs/model-privacy.md` (FIN-366).
[shared/review/consent.md](../shared/review/consent.md)
- Dev authentication and transport hooks (`insecure-dev`, dev verifiers, reflection, peer dial overrides) cannot be enabled in `stage` or `prod`. The optional stage fake model uses numeric HTTP loopback with verified service/user JWT; it does not relax identity.
[shared/review/uploads.md](../shared/review/uploads.md)
- New dependencies: flag a new library that gets network, storage or data access, so the owner decides on it.

### Tests

The criterion is not a percentage of lines but whether the use cases of the changed functionality are covered; the
80% per-suite statements target in Tests is the author's minimum, and meeting it does not settle this check. For
each behaviour the PR adds or changes:

[shared/review/service-use-cases.md](../shared/review/service-use-cases.md)

### Checklist

[shared/review/service-checklist.md](../shared/review/service-checklist.md)
- A new client-facing error goes through `finerr`; a new reason or metadata key exists in `contracts` first.
[shared/review/object-access.md](../shared/review/object-access.md)
- A new migration follows `docs/migrations.md` and passes squawk and up → down → up.
- A new metric has bounded labels and is listed in `docs/server.md`; a new setting is declared in `Vars` and the
  tables of `docs/config.md` are regenerated, not edited by hand.
- Each suite meets its own statements threshold; coverage reports do not replace the scenario review above.

## Renovate automation

[shared/renovate/automation.md](../shared/renovate/automation.md)

## Stage artifacts (FIN-148)

[shared/stage/publisher.md](../shared/stage/publisher.md)

[shared/stage/workflows.md](../shared/stage/workflows.md)

## Shared Go CI (FIN-372)

FIN-524: `shared-remote-ci.yml@main` sends same-repository PR and main push identities to the private infra broker.
Keep the required go, lint, image and PR migrations gates and verify the current run attempt at each gate.
The trusted relay uses `GO_MODULES_TOKEN` to check out the resolved go-ci revision and `RENOVATE_POLICY_TOKEN`
with Actions: write on `fin-assist/infra` to dispatch and read its run. Infra prepares private dependencies,
then runs service code in separate jobs without cross-repository credentials. The private infra run stores the
cache, coverage and image artifacts. Re-run all jobs when retrying an incomplete relay attempt.
Add new private dependency repositories to the reviewed infra allowlist before changing Go manifests.
To repeat a run locally, set `FINASSIST_CI_REVISION` to its reported go-ci SHA.

Shared lint and script tests require Python 3.11+ with PyYAML.

[shared/ci/lint.md](../shared/ci/lint.md)



## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)

[shared/ci/service-tooling.md](../shared/ci/service-tooling.md)
