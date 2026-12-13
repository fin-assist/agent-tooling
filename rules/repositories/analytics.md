# Instructions for code agents

The Go service `analytics` of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank, operations,
analytics, LLM assistant): it stores the ready personal metrics `bank-statement-data` sends and builds the Analytics
screen from them. FIN-416/420 additionally composes a regular-payment update solely from the verified BSD
MetricProjection supplied by BFF; Apply commits only its marker, never a financial snapshot or overlay.
It does not reaggregate operations or choose financial bases/thresholds: only the display
quantities of `docs/calc.md` 1/5/10 and `docs/api.md` 6.1 are derived from persisted aggregates
(monthly balance shares, textual comparisons/ratios, the collapsed payment remainder). Made from
`fin-assist/go-service-template`. Read by Claude Code (through `CLAUDE.md`) and by Codex. This file is the orientation
map: read it and `README.md` first, then open only what the task touches.

## Keep this file current

[shared/documentation/services.md](../shared/documentation/services.md)

## Stage artifacts (FIN-148)

[shared/stage/publisher.md](../shared/stage/publisher.md)

[shared/stage/workflows.md](../shared/stage/workflows.md)

## Where things are decided

[shared/decisions/service-contracts.md](../shared/decisions/service-contracts.md)
- Shared code: Go libraries made from `fin-assist/go-library-template` (FIN-118) — `go-identity`, `go-idempotency`,
  `go-outbox`, `go-tombstone`; infrastructure uses `go-grpc` v0.3.0, `go-migrate` v0.1.1, `go-worker` v0.1.0 and
  `go-postgres` v0.7.0 (FIN-257). The service imports needed libraries at tagged versions and wires
  them in `internal/app` by the «Внедрение» section of their README; versions and compatibility — `docs/releasing.md`
  of the library template.
  Code that more than one service needs goes into a library (its own FIN issue), not into a copy here.
[shared/decisions/architecture.md](../shared/decisions/architecture.md)

## Repository map

| What | Where |
|---|---|
| Commands `serve`, `migrate`: listeners, shutdown | `cmd/analytics/` (`serve.go`, `migrate.go`) |
| Assembly: identity, pools, server; wiring of adapters, usecases and handlers (`wire()`), the access table (`AccessPolicy()`), migration sources | `internal/app/` (`app.go`, `wire.go`) |
| The whole service in-process for API tests | `internal/app/apitest/` |
| Entities, invariants and cross-layer constants (values only; no pgx, gRPC or generated code) | `internal/domain/` |
| Usecases and the interfaces of repositories and clients they need | `internal/<feature>/`; the stored metrics — `internal/metrics/` |
| Validated batch of UpsertUserMetrics: domain types and every rule of «Инварианты в коде сервиса» | `internal/domain/metrics.go` |
| Identity assembly (go-identity `NewAssembly`) and tombstone admission | `internal/app/identity.go`, `internal/app/app.go`; settings — `internal/config/identity.go` |
| gRPC server, interceptors, access table types, identity and tombstone interfaces | `github.com/fin-assist/go-grpc/server`; rules — `docs/server.md` |
| gRPC handlers (messages ↔ usecases) | `internal/adapter/grpc/<feature>/`; UpsertUserMetrics/ListPeriods/GetAnalytics — `internal/adapter/grpc/metrics/` (proto ↔ domain conversion); screen selection — `internal/metrics/analytics.go`; presentation and per-block deadlines — `composer.go`, `charts.go`, `insights.go`, `presentation.go`, `calendar_labels.go`, `all_time.go`, `tile_groups.go`, `forecast_history.go` (the completed source-revision inventory of monthly coverage explains forecast locks without changing calculations) |
| Pools, transaction manager, repositories | `internal/adapter/postgres/`; rules — `docs/migrations.md`, «Запросы на pgx» |
| Migration runner and the PostgreSQL for tests | `github.com/fin-assist/go-migrate`, its public `migratetest`, `internal/testdb/` |
| SQL migrations (embedded) | `migrations/`; rules — `docs/migrations.md` |
| Database schema: tables, invariants, the versioned upsert of `UpsertUserMetrics`, the read queries | `docs/schema.md`; the write, ListPeriods and purge SQL and the snapshot → rows mapping — `internal/adapter/postgres/metrics.go`; the single-statement GetAnalytics read and domain row mapping — `internal/adapter/postgres/analytics.go`; tests on PostgreSQL — `metrics_schema_test.go`, unit tests of the mapping — `metrics_mapping_unit_test.go` and `analytics_unit_test.go` (same package) |
| Clients of other services, service token source | `github.com/fin-assist/go-grpc/client`; future peer-specific adapters in `internal/adapter/client/` |
| Background jobs | `github.com/fin-assist/go-worker`; future jobs in `internal/worker/` |
| Configuration: every variable with its default and description | `internal/config/vars.go` (`Vars`); generated tables — `docs/config.md` |
| Request-scoped values (request ID, caller, user, bank-bff hints) | `github.com/fin-assist/go-grpc/reqctx` |
| Logger, metrics endpoint, readiness | `internal/logx/`, `internal/ops/` |
| Grafana dashboard for analytics | `deploy/grafana/analytics.json` |
| Image, local run, stand | `Dockerfile`, `compose.yaml`, `Makefile`, `deploy/systemd/` |
| CI, lint | `.github/workflows/ci.yml`, `.finassist-ci.json` (shared source and overrides) |
| Service versions, release notes and repeatable GitHub Release | `CHANGELOG.md`, `docs/releasing.md`, `.github/workflows/release.yml`, `scripts/changelog.py` |
| Dependency updates | `renovate.json` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

[shared/repository/analytics-and-assistant.md](../shared/repository/analytics-and-assistant.md)

FIN-369 persists bounded open source revisions in nullable JSONB on state and period headers. Private JSONB envelopes bind revisions to the exact row calc_version, checked on reads; newer user headers/removal markers invalidate state proof once per coherent read, including rollback/rollforward. Legacy metadata stays unknown; state revisions are the producer's final inventory completion proof (cleared and ACKed before parts, restored only after every part/removal ACK), independently of the user-action flag. GetAnalytics intersects the selected header with the used screen state; ListPeriods intersects the headers its existing mode selection actually reads with that state. Stored non-integer/null values fail closed instead of becoming known zero. Domain validation and DTO conversion refuse invalid revisions before writing with the existing bare internal ingest error. See docs/schema.md, «Ревизии исходных данных».

[shared/build/go-toolchain.md](../shared/build/go-toolchain.md)
[shared/build/docker.md](../shared/build/docker.md)
- `make lint` runs the pinned golangci-lint through `go run`; no separate install.
[shared/build/service-coverage.md](../shared/build/service-coverage.md)
- Every test or lint run gets a timeout (`timeout 600 make test` or the tool's own): a hung run blocks the session.
- A local `serve` for a smoke check: `ENV=dev AUTH_MODE=insecure-dev SERVICE_NAME=analytics DB_PRIMARY_DSN=… make run`;
  `/readyz` on `HTTP_ADDR` requires PostgreSQL and fresh user keys in verify mode, plus fresh Kubernetes keys in prod.

## Principles

Priorities when they pull apart, in this order:

[shared/principles/priorities.md](../shared/principles/priorities.md)

[shared/principles/services.md](../shared/principles/services.md)

## Writing code

[shared/go/repeated-literals.md](../shared/go/repeated-literals.md)

- Code, comments, identifiers, commit messages — English. `docs/*.md`, `README.md`, PR title and description —
  Russian. Comments where the logic is not obvious; a doc comment on every exported identifier.
  Exception: `COMMENT ON TABLE` and `COMMENT ON COLUMN` in migrations are Russian, one for every table and
  column (owner's request, FIN-113; `docs/migrations.md`, «Описания таблиц и столбцов»).
[shared/go/layers.md](../shared/go/layers.md)
[shared/go/service-errors.md](../shared/go/service-errors.md)
[shared/go/identity.md](../shared/go/identity.md)
[shared/go/sql-construction.md](../shared/go/sql-construction.md)
- Constraint errors (FIN-195): go-postgres owns the transaction mechanism. Adapters define one
  operation-specific mapper on the outer RunMapped, matching both SQLSTATE and constraint name;
  usecases see only domain errors and translate them with finerr per the method contract. Never
  install a global mapping or parse pgconn in a usecase. Deferred errors are mapped at actual COMMIT;
  nested work uses Run, not another mapper. Unknown violations remain INTERNAL. Never copy PgError.Detail
  or wrap the raw PgError into a domain error. See docs/migrations.md and mapping_test.go.
- Database: SQL with parameters only (`$1`), table and column names are constants. A usecase opens the transaction
  with `db.Run`; repositories take `db.Writer(ctx)` / `db.Reader(ctx)`; no calls to other services inside `Run`.
  `DB` delegates transactions to one `go-postgres` Manager per primary pool. Operation-specific constraint-to-domain
  mapping stays in PostgreSQL adapters through outer `RunMapped`; nested calls use `Run`. Foreign transaction
  contexts are rejected by the manager and by Writer/Reader, never silently sent to a pool. The metrics writes need no
  constraint mapping (requests are validated before writing; an unknown violation stays INTERNAL) and refuse to run
  outside db.Run (`ErrTransactionRequired`).
  Migrations follow `docs/migrations.md` (two releases for an incompatible change, `CONCURRENTLY` alone in a file).
- No validation or logic in the schema (owner's decision of 19.10.2026, FIN-194; `docs/migrations.md`, «Что можно
  в схеме»; Confluence «Архитектура» → «Миграции и доступ к БД» → «Что можно в схеме БД»): allowed are
  `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` with any `ON DELETE` / `ON UPDATE` action (`SET DEFAULT` included),
  `NOT NULL`, `DEFAULT`, indexes (unique, partial and expression ones included) and generated columns
  `GENERATED ALWAYS AS (…) STORED` (a value computed for storage or search, not validation); an identity column
  (`GENERATED ALWAYS AS IDENTITY`) is a key and is allowed too. Not allowed: `CHECK`, `EXCLUDE`, triggers, stored
  functions or procedures, domains with constraints. Value and state rules live in the service code;
  `docs/schema.md`, «Инварианты в коде сервиса», lists them, and a new rule adds its row there with its test.
  DDL inside a migration (a `DO` block creating initial partitions, `RAISE EXCEPTION` in an irreversible down
  file) runs once and is allowed.
  A cross-row invariant (a former `EXCLUDE`, «one active row», non-overlapping intervals) is expressed by a unique
  index where possible (a partial `UNIQUE`, for example); otherwise code checks it under a lock in the same `db.Run`
  — `SELECT … FOR UPDATE` of the parent row or a transaction-level advisory lock, `pg_advisory_xact_lock(key)`
  (released on `COMMIT` / `ROLLBACK`; a session `pg_advisory_lock` would stay on the pooled connection) — and an
  integration test with two concurrent writers on PostgreSQL covers it.
- Clients of other services: `client.Dial` with `Retry` listing only reads and methods idempotent by construction;
  the context carries the deadline.
[shared/go/service-time.md](../shared/go/service-time.md)
[shared/go/money.md](../shared/go/money.md)

## Tests

Business suite boundaries are independent: integration calls domain services/adapters with real
PostgreSQL transactions/repositories. Full-assembly scenarios using generated public gRPC clients
belong to API only; duplicating their helper under an integration name does not establish an
integration suite or its coverage threshold.

[shared/tests/service-scope.md](../shared/tests/service-scope.md)
[shared/tests/service-integration.md](../shared/tests/service-integration.md)
[shared/tests/service-api.md](../shared/tests/service-api.md)

Also:

[shared/tests/service-bug-fixes.md](../shared/tests/service-bug-fixes.md)
- The measurable gate is at least 80% of all production-code statements for each of unit, integration and API
  separately (`make cover`, README and `docs/testing.md`). Combined coverage cannot compensate for a failing suite.
  Name every test `TestUnit…`, `TestIntegration…` or `TestAPI…` and every fuzz target `FuzzUnit…`, `FuzzIntegration…`
  or `FuzzAPI…` (its seed corpus runs in that suite); classify it by its actual dependencies and assembly.
  `make test-names` and CI reject unclassified Test/Fuzz names and any `Example…` (it would run outside all three
  suites) using native `go test -race -list` (FIN-290); every collect target requires this classification first.

## Checks

[shared/checks/service-ci.md](../shared/checks/service-ci.md)

[shared/checks/service-scripts.md](../shared/checks/service-scripts.md)

Use native Go profiles and pinned go-test-coverage v2.23.0. All three suites use `-race -count=1 -timeout=8m`
and `-coverpkg=./...` with the same whole-module denominator and no production-file exclusions. Generated code and
non-test `internal/app/apitest`/`internal/testdb` helpers remain included. Each suite must execute tests with no failures/skipped tests;
missing, empty, header-only and zero-statement profiles fail before the percentage tool runs. PostgreSQL is mandatory
(`CI=true`). The tool merges profiles for the supplemental combined result and rounds to one decimal before gating.
No custom percentage parser or changed-line calculation. Private infra reports unit/integration/api/combined and stores the
profiles, execution evidence and native tool reports. Open its exact run through the source relay summary. Fork PRs cannot post comments. See `docs/testing.md` for the
honest baseline and the absent business API; configuring gates does not satisfy the unfinished service criteria.

## Workflow

[shared/workflow/service-branches.md](../shared/workflow/service-branches.md)
- After the PR is open and all planned changes are pushed, request a review with one PR comment in Russian addressed
  to both reviewers; it starts with `@codex @claude`:

[shared/workflow/service-request.md](../shared/workflow/service-request.md)

[shared/workflow/review-integrations.md](../shared/workflow/review-integrations.md)
<!-- local-only -->
[shared/workflow/service-review.md](../shared/workflow/service-review.md)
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

- Write all review comments in Russian (summary and inline). Identifiers and quotes stay as they are.
[shared/review/service-findings.md](../shared/review/service-findings.md)

### Security

[shared/review/service-security.md](../shared/review/service-security.md)
[shared/review/secrets.md](../shared/review/secrets.md)
[shared/review/sql.md](../shared/review/sql.md)
[shared/review/consent.md](../shared/review/consent.md)
- Dev and test hooks (`insecure-dev`, dev verifiers, reflection, fixtures) cannot be enabled in `stage` or `prod`.
[shared/review/uploads.md](../shared/review/uploads.md)
- New dependencies: flag a new library that gets network, storage or data access, so the owner decides on it.

### Tests

Check the independent suite boundaries in Tests; duplicated public RPC helpers do not count as integration coverage.

[shared/review/use-case-coverage.md](../shared/review/use-case-coverage.md)

[shared/review/service-use-cases.md](../shared/review/service-use-cases.md)

### Checklist

[shared/review/service-checklist.md](../shared/review/service-checklist.md)
- A new client-facing error goes through `finerr`; a new reason or metadata key exists in `contracts` first.
[shared/review/object-access.md](../shared/review/object-access.md)
[shared/review/service-migrations.md](../shared/review/service-migrations.md)
- A new metric has bounded labels and is listed in `docs/server.md`; a new setting is declared in `Vars` and the
  tables of `docs/config.md` are regenerated, not edited by hand.
[shared/review/coverage.md](../shared/review/coverage.md)

## Renovate automation

[shared/renovate/automation.md](../shared/renovate/automation.md)

## Shared infrastructure (FIN-257)

The service keeps CLI/listener ownership, configuration, access policy, migration sources, PostgreSQL routing and error mapping. Shared interceptors/client/reqctx, migration runner/test harness, pool lifecycle and worker supervision are imported from released libraries; no local transport/runner copies remain. Integration/API tests retain the real analytics migration and schema; operational API tests never register fake business RPCs or SQL. Unit assembly/lifecycle ports do not open a database or network.

## Identity, tombstones and stored metrics (FIN-330)

- FIN-282: `AUTH_MODE=verify` is go-identity v0.4.0 `NewAssembly` in `internal/app/identity.go`: ENV=prod Kubernetes
  ServiceAccounts, ENV=stage file keys, user JWTs from `user.GetSigningKeys` (`PEER_USER_ADDR`); verify in dev and an
  incomplete setting fail startup in config and in `app.New`, never a weaker mode. The `identity-keys` job refreshes
  the key caches; the user connection closes after the jobs. Keep the go-grpc server chain, no second identity
  interceptor. go-grpc is v0.3.0: a mixed-model call of bank-bff without a valid user token is INVALID_TOKEN.
- go-tombstone v0.1.0 replaces NoTombstones: its migration source precedes the service; admission reads the primary
  on every user call (TOKEN_REVOKED); every user-data write calls `Guard` first in its db.Run, and a deleted user's
  system event is OK without effects. PurgeUserData is the library's DeletionServer with `Metrics.Purge`.
- FIN-283: UpsertUserMetrics validates the whole batch (`domain.Upsert.Validate`, bare INVALID_ARGUMENT) before one
  READ COMMITTED transaction: guard → state → headers/markers (removal compared with the greater version of both
  modes; relies on the guard's per-user serialization) → children of the applied keys. ListPeriods takes the user
  from the verified sub (a different request user_id is refused) or from user_id of the assistant system call.
  GetAnalytics is FIN-5: during rebuilding, source IANA is unknown and unverified day captions are suppressed; period keys and stored financial ranges/filters are preserved (docs/server.md). A schema or query change updates `docs/schema.md` and its tests.

## Shared Go CI (FIN-372)

[shared/ci/service-inputs.md](../shared/ci/service-inputs.md)

Shared lint and script tests require Python 3.11+ with PyYAML.

[shared/ci/lint.md](../shared/ci/lint.md)



FIN-391: GetAnalytics and ListPeriods use the canonical validation helper in grpc/metrics/analytics.go; BadRequest violations require a non-empty INVALID_FORMAT reason for finerr.ToREST. Incompatible coarse keys remain invalid; client navigation selects its own exact key.

FIN-411: rolling_year/rolling_quarter (PeriodType5/6) use a rolling periodSelection alongside calendarSelection/allTimeSelection, with coverage-anchored calendar clamping; internal/domain/civil.go resolves first-real IANA boundaries for midnight gaps/repeats and skipped dates. Persist MonthlyPoint.calculation_range in existing metric details; render it as the point range and navigate by the full calendar month key. Missing/mismatched delivery is unavailable, not uncovered zero. Rolling ListPeriods reads state and both available headers in one SQL snapshot, selecting the first matching range (WITHOUT-first among matching headers); pure domain RollingPeriods shares RollingRange/TimeRange.SameBounds with screen selection. State ingest rejects a data_to that is not the first real profile civil-day instant via ValidateIngest; read-side Validate preserves legacy invariants. See docs/server.md and docs/schema.md; no schema migration or operation reaggregation.

## FIN-416 runtime boundaries

Released contracts gen/go v0.12.0 add block help tags and order (FIN-501/503). v0.11.0 introduced MarkRecalculating, ApplyRegularPaymentDismissal, GetChartPage, help_text
and source time_zone. Changes usecase owns the local marker/composition transaction and tombstone guard;
gRPC regular_projection.go validates the bounded supplied payload before any effect. No BSD client, own regular
baseline, overlay, retired-through state or extra final protocol belongs here. Chart pages and GetAnalytics read
primary in coherent read-only transactions; stateless page cursors never write/clean up database rows.
The cursor only describes a position, never supplies SQL identity or access rights.
period_snapshot.time_zone is captured from its own ingest batch.
See docs/server.md and docs/schema.md for invariants and rollout. The separate FIN-416 copy PR owns balance
caption/annual forecast title; do not fold unrelated copy changes into this runtime increment.

## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)

[shared/ci/service-tooling.md](../shared/ci/service-tooling.md)
