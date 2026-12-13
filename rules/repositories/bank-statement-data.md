# Instructions for code agents

`bank-statement-data` — the Go service of «Понятные финансы» (B2C personal finance) that owns statement imports (OFX
from T-Bank), accounts, operations and their source records, categories, regular payments and «не подписка» marks,
and computes the personal metrics it sends to `analytics` (grpc-api.md 7.2). Made from `fin-assist/go-service-template`
(FIN-190). Read by Claude Code (through `CLAUDE.md`) and by Codex. This file is the orientation map: read it and
`README.md` first, then open only what the task touches.

## Keep this file current

[shared/documentation/services.md](../shared/documentation/services.md)

## Where things are decided

[shared/decisions/service-contracts.md](../shared/decisions/service-contracts.md)
- Shared code: Go libraries made from `fin-assist/go-library-template` (FIN-118) — `go-identity`, `go-idempotency`,
  `go-outbox`, `go-tombstone`, `go-postgres`, `go-grpc`, `go-http-outcome`, `go-migrate`, `go-worker`. The service imports tagged versions and wires them in `internal/app`
  by the «Внедрение» section of their README; versions and compatibility — `docs/releasing.md` of the library template.
  Code that more than one service needs goes into a library (its own FIN issue), not into a copy here.
[shared/decisions/architecture.md](../shared/decisions/architecture.md)

## Repository map

| What | Where |
|---|---|
| Commands `serve`, `migrate`: listeners, shutdown | `cmd/bank-statement-data/` (`serve.go`, `migrate.go`) |
| Assembly: identity, pools, server; wiring of adapters, usecases and handlers (`wire()`), the access table (`AccessPolicy()`), migration sources | `internal/app/` (`app.go`, `wire.go`) |
| The whole service in-process for API tests | `internal/app/apitest/` |
| Entities, account kind/display constants, shared metric statuses/reference kinds and invariants (no pgx, gRPC or generated code) | `internal/domain/` |
| Usecases and the interfaces of repositories and clients they need | `internal/<feature>/`; financial calculator — `internal/calculating/`, shared definition catalog/classification and cancellable IANA calendar helpers — `internal/accounting/` |
| Shared gRPC server, client and request context | `github.com/fin-assist/go-grpc/{server,client,reqctx}` v0.3.0; service wiring — `internal/app/`, `docs/server.md` |
| Object Storage client and outbound HTTP metrics | `internal/adapter/objectstore/` uses `github.com/fin-assist/go-http-outcome/httpmetric` v0.3.0. Metric names and labels are in `docs/server.md`. |
| gRPC handlers (messages ↔ usecases) | `internal/adapter/grpc/<feature>/` |
| Primary/replica routing, go-postgres.OpenPools/transaction adapter, repositories | `internal/adapter/postgres/`; rules — `docs/migrations.md`, «Запросы на pgx» |
| Migration runner and public test harness | `github.com/fin-assist/go-migrate` / `migratetest` v0.2.1; ordered service sources — `internal/app/` |
| Fixture configuration defaults read from canonical config declarations (no separate defaults) | `internal/testconfig/`; never wired into serve; counted in every profile |
| Test PostgreSQL server selection (not runtime business code) | `internal/testdb/`; public migratetest creates/checks databases; counted in every profile |
| Stand identity for verify-mode tests: key files, signed tokens, user GetSigningKeys peer | `internal/testidentity/`; never wired into serve; counted in every profile |
| SQL migrations (embedded) and schema constraint tests | `migrations/` (`schema_test.go`); rules — `docs/migrations.md`, schema and code invariants — `docs/schema.md` |
| Application-specific peer adapters, when needed | `internal/adapter/client/<peer>/`; shared dialing/token contracts — go-grpc/client |
| Shared job lifecycle; operation partition maintenance (`operation-partitions`, UTC yearly DDL) | `github.com/fin-assist/go-worker` v0.1.2; `internal/worker/partitions/` |
| Configuration: every variable with its default and description; daily recalc offset is explicitly passed by app to repositories | `internal/config/vars.go` (`Vars`); generated tables — `docs/config.md` |
| Request-scoped values (request ID, caller, user, bank-bff hints) | `github.com/fin-assist/go-grpc/reqctx` |
| Logger, metrics endpoint, readiness | `internal/logx/`, `internal/ops/` |
| Image, local run, stand | `Dockerfile`, `compose.yaml`, `Makefile`, `deploy/systemd/` |
| CI, lint | `.github/workflows/ci.yml`, `.finassist-ci.json` (shared source and overrides) |
| Service versions, release notes and repeatable GitHub Release | `CHANGELOG.md`, `docs/releasing.md`, `.github/workflows/release.yml`, `scripts/changelog.py` |
| Dependency updates | `renovate.json` |
| PR review by Claude | `.github/workflows/claude.yml` |

FIN-193 wires weekly/startup operation-partitions maintenance in internal/worker/partitions and adapter/postgres/partitions.go; read docs/migrations.md for runtime role ownership/CREATE requirements and docs/server.md for the bounded missing-partition gauge.
FIN-258 keeps only service routing/assembly adapters locally. Do not copy library internals back into the service
or add dummy RPCs, SQL or jobs. FIN-267: AUTH_MODE=verify is go-identity v0.4.0 NewAssembly (prod: Kubernetes
ServiceAccounts, stage: file-key stand JWTs; user JWTs by user.GetSigningKeys through PEER_USER_ADDR, refreshed by
the identity-keys job); any other ENV with verify fails startup, insecure-dev stays dev-only in config and app.New.
go-tombstone v0.1.1 supplies the first migration source and the primary-backed go-grpc admission (TOKEN_REVOKED).
FIN-342 wires guarded import writes, UserDeletionService.PurgeUserData and settings sync.
Import usecases/rules/results live in internal/importing; adapters in adapter/{ofx,objectstore,statementwire,grpc/statements,postgres}.
FIN-411 adds coverage-anchored rolling_year/rolling_quarter singleton snapshots in both modes, exact monthly calculation_range slices and catalog generation3 backfill. New periodBuilder implementations reuse factual calculation without calendar forecasts/comparisons; consumers must support gen/go/v0.9.0 before producer rollout. Read docs/calculations.md and docs/recalculation.md.
FIN-400 adds the all_time singleton to both modes and the complete daily/source-change inventory; catalog generation 2 uses the existing silent bounded backfill, with unchanged metric definition versions and source revisions. Never derive all_time by summing rounded monthly metrics or resurrect it without coverage. Read docs/calculations.md and docs/recalculation.md.
FIN-355 assembles App.Calculations for internal worker use: both transfer modes, pure calculation from committed facts, durable regular/merchant UUIDs and metricswire typed ingest projection; read docs/calculations.md. No calculation RPC/job/delivery is added.
FIN-369 producer persists source revisions with the existing metrics_publication.state JSON and immutable delivery bytes; full-calendar period pairs and final state share a vector read under the same user lock. Mandatory clearing (including daily) and chunk states omit vectors; delivery ACK barriers gate clearing, parts, then final state. Stored previous state retains original provenance; legacy remains unknown. ToolFacts omits uploads while any done upload lacks raw coverage provenance. See docs/recalculation.md.
FIN-6 versions metric definitions in accounting; calculating captures each DefinitionVersion and metricswire preserves it. The same metrics-recalculation job checkpoints a bounded global historical scan in metrics_backfill and enqueues registry_only rows into recalc_queue; no per-user registry version exists (FIN-196). Catalog release locks precede tombstone/user locks; completed scans avoid exclusive locks. Old generations cannot publish after a new release, and user actions override registry_only. metrics_publication.pending_user_action records the announced public cause separately from the internal resume marker, so a later source edit promotes a silent pending before coverage recovery. Read docs/recalculation.md before registry/replay/rollout changes.
FIN-357 assembles App.Recalculations, metrics-recalculation/metrics-outbox jobs and mandatory PEER_ANALYTICS_ADDR. Read docs/recalculation.md before queue/version/delivery changes; internal/covering repairs missing source range provenance from verified retained OFX outside SQL, with per-upload CAS progress. FIN-424 refreshes unread closures in the same user transaction after a successful coverage CAS; its evidence snapshot omits operations and allows other legacy files to remain pending. metrics_delivery owns immutable financial payloads with a cascading user FK, generic go-outbox events carry only opaque StringValue IDs.
FIN-579 reads a short source snapshot before computing. A worker-only PostgreSQL lock excludes concurrent workers, and a fresh queue token cancels stale work and fences writes to outbox under the source lock. See docs/recalculation.md.
FIN-416 routes durable true markers through the existing go-outbox v0.2.1 dispatcher and metricswire adapter, migrations 000010–000011, paired inclusive import config dates and the FIN-420 fresh regular projection (contracts v0.11.0). The existing calculator definition and a precommit typed 3 MiB validator own the projection. The opaque regular-payment ID and immutable target are published in the assignment transaction; a distinct target lane prevents financial RPC head-of-line blocking. There is no custom marker queue or worker. Dismissal targets never reserve the publication counter; read docs/operations.md and docs/recalculation.md.
FIN-356 assembles App.Operations and registers Operations/Categories/RegularPayments RPCs; read docs/operations.md. Public reads use coherent replica/primary snapshots; search streams bounded candidates and shared recognition statistics. Writes reuse import rules under user/tombstone locks and enqueue all dependent months; FIN-357 owns worker/delivery. Generic merchant and small-observation tokens have distinct semantics.
FIN-358 registers AssistantToolsService for verified assistant system calls only; tools share the public streaming selection and calendar rules. Read docs/assistant-tools.md. Merchant IDs are created atomically with import/rule writes and migration 000008 backfills existing history, so tools remain read-only on coherent replicas.
Read docs/import.md before changing staged admission, permanent erasure fences or two-phase purge.
Object barrier uses a separately owned pool; remote I/O is forbidden inside data transactions.
The dedicated bucket must never enable versioning/Object Lock/marker expiration; CheckBucket precedes listeners.
FIN-382 uses mandatory default aws:kms encryption with the configured expected key, checked at startup and uncached
before every original/fence PUT in one <=10s budget. No explicit SSE request parameters or configurer role are needed.
PUT/GET encryption response proof is mandatory before success/body exposure. Configuration-to-write is not atomic:
operators must keep defaults immutable; a mismatching PUT response is an uncertain outcome, never confirmed erasure.
Shared TLS object fixtures live in internal/testobjects and remain counted in every profile.
Pass the service logger, metric registry and worker clock/restart settings explicitly; library defaults
are not a substitute for existing service behaviour. go-postgres is pinned at v0.7.0. Paths with <feature>, <peer>
and <job> describe future application code only, not actual empty directories in the template.

The service test entrypoint selects a PostgreSQL18 admin DSN (external server or testcontainer) in internal/testdb.
Public migratetest.DSN(t, adminDSN) creates and cleans its own isolated database;
migratetest.CheckUpDownUp(t, dsn, source) uses the supplied database without owning/dropping it.
Keep cleanup and cancellation bounded. internal/testconfig, internal/testdb and internal/app/apitest ordinary .go files remain counted
in all three service profiles; there is no service pgtest exclusion. See docs/testing.md.

### Stack

[shared/repository/statement-and-template.md](../shared/repository/statement-and-template.md)

[shared/build/go-toolchain.md](../shared/build/go-toolchain.md)
[shared/build/docker.md](../shared/build/docker.md)
- `make lint` runs the pinned golangci-lint through `go run`; no separate install.
[shared/build/service-coverage.md](../shared/build/service-coverage.md)
- Every test or lint run gets a timeout (`timeout 600 make test` or the tool's own): a hung run blocks the session.
- A local `serve` smoke check additionally requires `OBJECT_STORAGE_BUCKET`, `OBJECT_STORAGE_KMS_KEY_ID` and
  `OBJECT_STORAGE_IAM_TOKEN_FILE`, a reachable private Yandex bucket and IAM permissions for `CheckBucket`.
  With those configured: `ENV=dev AUTH_MODE=insecure-dev SERVICE_NAME=bank-statement-data DB_PRIMARY_DSN=… make run`.
  There is no production dev-memory/local-file object store; CheckBucket runs before listeners. For isolated validation
  use the real-PostgreSQL/TLS API fixtures, not a claimed local serve without cloud prerequisites. `/readyz` on `HTTP_ADDR` requires PostgreSQL and fresh user keys in verify mode, plus fresh Kubernetes keys in prod and drops to 503 at SIGTERM, before `SHUTDOWN_DELAY` (FIN-289).

## Principles

Priorities when they pull apart, in this order:

[shared/principles/priorities.md](../shared/principles/priorities.md)

[shared/principles/services.md](../shared/principles/services.md)

## Writing code

[shared/go/repeated-literals.md](../shared/go/repeated-literals.md)

- Code, comments, identifiers, commit messages — English. `docs/*.md`, `README.md`, PR title and description —
  Russian. Comments where the logic is not obvious; a doc comment on every exported identifier.
  Exception: `COMMENT ON TABLE` and `COMMENT ON COLUMN` in migrations are Russian, one for every table and
  column (owner's request, FIN-111; `docs/migrations.md`, «Что можно в схеме»).
[shared/go/layers.md](../shared/go/layers.md)
- Errors to callers: only `finerr` constructors (`finerr.NotFound()`, `finerr.LimitExceeded(resetsAt)`).
  `status.Error`, `status.New`, `errdetails.ErrorInfo` are forbidden by the linter; an internal refusal is a bare
  code through `bare()` in the server package. A new client reaction needs a new code in `contracts` first. A
  handler may return a `finerr` error wrapped with `%w` or any other error: the interceptor sends the caller the
  unwrapped status or a bare `INTERNAL` (`CANCELLED` / `DEADLINE_EXCEEDED` for context errors) and logs the
  original, so no text of a wrapped error leaves the process (the tagged go-grpc/server contract linked from `docs/server.md`).
[shared/go/identity.md](../shared/go/identity.md)
[shared/go/sql-construction.md](../shared/go/sql-construction.md)
- Database: SQL with parameters only (`$1`), table and column names are constants. A usecase opens the transaction
  with `db.Run` (delegated to `go-postgres`); repositories take `db.Writer(ctx)` / `db.Reader(ctx)`;
  no calls to other services inside `Run`.
  Migrations follow `docs/migrations.md` (two releases for an incompatible change, `CONCURRENTLY` alone in a file).
- Constraint errors (FIN-195): go-postgres owns the transaction mechanism. Adapters define one
  operation-specific mapper on the outer RunMapped, matching both SQLSTATE and constraint name;
  usecases see only domain errors and translate them with finerr per the method contract. Never
  install a global mapping or parse pgconn in a usecase. Deferred errors are mapped at actual COMMIT;
  nested work uses Run, not another mapper. Unknown violations remain INTERNAL. Never copy PgError.Detail
  or wrap the raw PgError into a domain error. See docs/migrations.md and internal/adapter/postgres/transactions_test.go.
- No validation or logic in the schema (FIN-194, `docs/migrations.md` «Что можно в схеме»): allowed are `PRIMARY KEY`,
  `UNIQUE`, `FOREIGN KEY` with any `ON DELETE` / `ON UPDATE` action (`SET DEFAULT` included), `NOT NULL`, `DEFAULT`,
  indexes (unique, partial and expression ones included) and generated columns `GENERATED ALWAYS AS (…) STORED` (a
  value computed for storage or search, not validation); an identity column (`GENERATED ALWAYS AS IDENTITY`) is a
  separate case, a key, and is allowed too. Not allowed: `CHECK`, `EXCLUDE`, triggers, stored functions or procedures,
  domains with constraints. Such invariants live in `internal/domain` or the usecase with unit tests; actions on a
  write (`pg_notify` included) run in the service's own `db.Run`. DDL inside a migration (a `DO` block creating the
  initial set of partitions, `RAISE EXCEPTION` in an irreversible down file) runs once on `migrate up` /
  `migrate down`, is not runtime logic and is allowed. Future partitions are created by the service's job, never
  `pg_partman` (`docs/migrations.md`, «Партиции»).
  A cross-row invariant (a former `EXCLUDE`, «one active row», non-overlapping intervals) is expressed by a unique
  index where possible (a partial `UNIQUE`, for example); otherwise code checks it under a lock in the same `db.Run`
  — `SELECT … FOR UPDATE` of the parent row or a transaction-level advisory lock, `pg_advisory_xact_lock(key)`
  (released on `COMMIT` / `ROLLBACK`; a session `pg_advisory_lock` would stay on the pooled connection) — and an
  integration test with two concurrent writers on PostgreSQL covers it.
  Every such rule of this service has its row in «Инварианты в коде сервиса» of `docs/schema.md`; a new rule adds
  its row there.
- Clients of other services: `client.Dial` with `Retry` listing only reads and methods idempotent by construction;
  the context carries the deadline.
[shared/go/service-time.md](../shared/go/service-time.md)
[shared/go/money.md](../shared/go/money.md)

## Tests

[shared/tests/service-scope.md](../shared/tests/service-scope.md)
- **Integration tests — all new functionality.** Every new or changed behaviour is tested against its real
  dependencies: repositories, migrations, transactions and locks against PostgreSQL (service `internal/testdb.DSN`, shared `go-migrate/migratetest`), not mocks of
  pgx — the SQL itself is what is tested; clients of other services against a fake gRPC server on bufconn
  (retries, deadlines, metadata); jobs and the outbox through a real run. Every migration passes up → down → up
  (`migrations/migrations_test.go`).
[shared/tests/service-api.md](../shared/tests/service-api.md)

Also:

[shared/tests/service-bug-fixes.md](../shared/tests/service-bug-fixes.md)
- The measurable gate is at least 80% of all production-code statements for each of unit, integration and API
  separately (`make cover`, README and `docs/testing.md`). Combined coverage cannot compensate for a failing suite.
  Name every test `TestUnit…`, `TestIntegration…` or `TestAPI…` and every fuzz target `FuzzUnit…`,
  `FuzzIntegration…` or `FuzzAPI…` (its seed corpus runs in that suite); classify it by its actual dependencies and
  assembly. `make test-names` and CI reject any other `Test`/`Fuzz` name and any `Example…` (a service has no public
  Go API, and an example cannot carry a suite prefix) using native `go test -race -list`; every collect target
  (`-run "^(Test|Fuzz)<Suite>"`) requires this classification first.

## Checks

[shared/checks/service-ci.md](../shared/checks/service-ci.md)

[shared/checks/service-scripts.md](../shared/checks/service-scripts.md)

Use native Go profiles and pinned go-test-coverage v2.23.0. All three suites use `-race -count=1 -timeout=8m`
and `-coverpkg=./...` with the same whole-module denominator and no production-file exclusions. Generated code and
non-test `apitest`/`testdb` helpers remain included. Each suite must execute tests with no failures/skipped tests;
missing, empty, header-only and zero-statement profiles fail before the percentage tool runs. PostgreSQL is mandatory
(`CI=true`). The tool merges profiles for the supplemental combined result and rounds to one decimal before gating.
No custom percentage parser or changed-line calculation. CI reports unit/integration/api/combined and uploads the
profiles, execution evidence and native tool reports. Fork PRs cannot post comments. See `docs/testing.md` for the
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

[shared/review/use-case-coverage.md](../shared/review/use-case-coverage.md)

[shared/review/service-use-cases.md](../shared/review/service-use-cases.md)

### Checklist

[shared/review/service-checklist.md](../shared/review/service-checklist.md)
- A new client-facing error goes through `finerr`; a new reason or metadata key exists in `contracts` first.
[shared/review/object-access.md](../shared/review/object-access.md)
- A new migration follows `docs/migrations.md` and passes squawk and up → down → up.
- A new metric has bounded labels and is listed in `docs/server.md`; a new setting is declared in `Vars` and the
  tables of `docs/config.md` are regenerated, not edited by hand.
[shared/review/coverage.md](../shared/review/coverage.md)

## Renovate automation

[shared/renovate/automation.md](../shared/renovate/automation.md)

## Stage artifacts (FIN-148)

[shared/stage/publisher.md](../shared/stage/publisher.md)

[shared/stage/workflows.md](../shared/stage/workflows.md)

## Shared Go CI (FIN-372)

FIN-524: `shared-remote-ci.yml@main` sends same-repository PR and main push identities to the private infra broker.
Keep the required go, lint, image and PR migrations gates and verify the current run attempt at each gate.
The trusted relay uses existing organization credentials without checking out service code. Private dependencies
are prepared in infra; the execution runners receive no cross-repository credentials. Source CI publishes no
private cache, coverage or image artifacts. Re-run all jobs when retrying an incomplete relay attempt.
Add new private dependency repositories to the reviewed infra allowlist before changing Go manifests.
To repeat a run locally, set `FINASSIST_CI_REVISION` to its reported go-ci SHA.

Shared lint and script tests require Python 3.11+ with PyYAML.

[shared/ci/lint.md](../shared/ci/lint.md)



FIN-395: importing.New receives the validated browser login URL from mandatory TBANK_LOGIN_URL; config.Load rejects empty/non-HTTPS destinations and app wiring passes it into GetImportConfig unchanged.

## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)

[shared/ci/service-tooling.md](../shared/ci/service-tooling.md)
