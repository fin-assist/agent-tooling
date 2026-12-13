# Instructions for code agents

A Go service of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank, operations, analytics, LLM
assistant), made from `fin-assist/go-service-template`. Read by Claude Code (through `CLAUDE.md`) and by Codex. This
file is the orientation map: read it and `README.md` first, then open only what the task touches.

## Keep this file current

[shared/documentation/services.md](../shared/documentation/services.md)

## Where things are decided

[shared/decisions/service-contracts.md](../shared/decisions/service-contracts.md)
- Shared code: Go libraries made from `fin-assist/go-library-template` (FIN-118) — `go-identity`, `go-idempotency`,
  `go-outbox`, `go-tombstone`, `go-postgres` (FIN-195/FIN-253), `go-grpc`, `go-migrate`, `go-worker` (FIN-246).
  The service imports them at tagged versions and wires them in `internal/app` by the
  «Внедрение» section of their README; versions and compatibility — `docs/releasing.md` of the library template.
  Code that more than one service needs goes into a library (its own FIN issue), not into a copy here.
[shared/decisions/architecture.md](../shared/decisions/architecture.md)

## Repository map

| What | Where |
|---|---|
| Commands `serve`, `migrate`: listeners, shutdown | `cmd/service/` (`serve.go`, `migrate.go`) |
| Assembly: identity, pools, server; wiring of adapters, usecases and handlers (`wire()`), the access table (`AccessPolicy()`), migration sources | `internal/app/` (`app.go`, `wire.go`) |
| Identity: `AUTH_MODE=verify` through go-identity v0.2.0 `NewAssembly` (prod Kubernetes, stage file keys, user keys from `GetSigningKeys`), job `identity-keys`, dev-only `insecure-dev` | `internal/app/identity.go`, `internal/config/identity.go`; rules — `docs/server.md` |
| The whole service in-process for API tests | `internal/app/apitest/` |
| Entities, invariants and cross-layer constants (values only; no pgx, gRPC or generated code) | `internal/domain/` |
| Usecases and the interfaces of repositories and clients they need | `internal/<feature>/` |
| Shared gRPC server, client and request context | `github.com/fin-assist/go-grpc/{server,client,reqctx}` v0.3.0; service wiring — `internal/app/`, `docs/server.md` |
| gRPC handlers (messages ↔ usecases) | `internal/adapter/grpc/<feature>/` |
| Primary/replica routing, go-postgres Metrics.OpenPools/transaction adapter, repositories | `internal/adapter/postgres/`; rules — `docs/migrations.md`, «Запросы на pgx» |
| Migration runner and public test harness | `github.com/fin-assist/go-migrate` / `migratetest` v0.1.1; ordered service sources — `internal/app/` |
| Test PostgreSQL server selection (not runtime business code) | `internal/testdb/`; public migratetest creates/checks databases; counted in every profile |
| SQL migrations (embedded) | `migrations/`; rules — `docs/migrations.md` |
| Application-specific peer adapters, when needed | `internal/adapter/client/<peer>/`; shared dialing/token contracts — go-grpc/client |
| Shared job lifecycle; application jobs when needed | `github.com/fin-assist/go-worker` v0.1.0; `internal/worker/<job>/` |
| Configuration: every variable with its default and description | `internal/config/vars.go` (`Vars`); generated tables — `docs/config.md` |
| Request-scoped values (request ID, caller, user, bank-bff hints) | `github.com/fin-assist/go-grpc/reqctx` |
| Canonical Grafana dashboard for gRPC services | `deploy/grafana/`; usage and metric availability in `docs/server.md`. The BFF dashboard lives in `fin-assist/go-bff-template` |
| Logger, metrics endpoint, readiness | `internal/logx/`, `internal/ops/` |
| Image, local run, stand | `Dockerfile`, `compose.yaml`, `Makefile`, `deploy/systemd/` |
| CI, lint | `.github/workflows/ci.yml`, `.finassist-ci.json` (shared source and overrides) |
| Service versions, release notes and repeatable GitHub Release | `CHANGELOG.md`, `docs/releasing.md`, `.github/workflows/release.yml`, `scripts/changelog.py` |
| Dependency updates | `renovate.json` |
| PR review by Claude | `.github/workflows/claude.yml` |

FIN-246 keeps only service routing/assembly adapters locally. Do not copy library internals back into the service
or add dummy RPCs, SQL or jobs. Preserve fail-closed verify identity and the explicit NoTombstones replacement
requirement. FIN-323: verify is one go-identity `NewAssembly`; any construction or configuration failure refuses
the start with no fallback, `ENV=dev` never uses verify, and `App.Close` releases the assembly after jobs stop.
Identity tests use a probe service in the real go-grpc chain only in `_test.go`; the template policy stays empty.
Pass the service logger, metric registry and worker clock/restart settings explicitly; library defaults
are not a substitute for existing service behaviour. go-postgres is pinned at v0.7.0. Paths with <feature>, <peer>
and <job> describe future application code only, not actual empty directories in the template.

The service test entrypoint selects a PostgreSQL18 admin DSN (external server or testcontainer) in internal/testdb.
Public migratetest.DSN(t, adminDSN) creates and cleans its own isolated database;
migratetest.CheckUpDownUp(t, dsn, source) uses the supplied database without owning/dropping it.
Keep cleanup and cancellation bounded. internal/testdb and internal/app/apitest ordinary .go files remain counted
in all three service profiles; there is no service pgtest exclusion. See docs/testing.md.

### Stack

FIN-433: Docker's builder compiler must match the exact `go` version in `go.mod` used by shared Go CI.
Keep `GOTOOLCHAIN=local` in the image and update both versions together; scripts/test_image_toolchain.py guards drift.
The PostgreSQL adapter caps the caller context at ten seconds. go-postgres budgets two seconds for all startup
primary Ping attempts and backoff and preserves earlier caller cancellation or deadlines. Failed startup closes
owned pools; pgx cleanup of an unresponsive established connection can take another fifteen seconds.
Successful pools remain usable after startup. Request, readiness and migration timeouts are separate.

[shared/repository/statement-and-template.md](../shared/repository/statement-and-template.md)

[shared/build/go-toolchain.md](../shared/build/go-toolchain.md)
[shared/build/docker.md](../shared/build/docker.md)
- `make lint` runs the pinned golangci-lint through `go run`; no separate install.
[shared/build/service-coverage.md](../shared/build/service-coverage.md)
- Every test or lint run gets a timeout (`timeout 600 make test` or the tool's own): a hung run blocks the session.
- A local `serve` for a smoke check: `ENV=dev AUTH_MODE=insecure-dev SERVICE_NAME=service DB_PRIMARY_DSN=… make run`;
  `/readyz` on `HTTP_ADDR` answers when the database does.

## Principles

Priorities when they pull apart, in this order:

[shared/principles/priorities.md](../shared/principles/priorities.md)

[shared/principles/services.md](../shared/principles/services.md)

## Writing code

[shared/go/repeated-literals.md](../shared/go/repeated-literals.md)

[shared/go/service-language.md](../shared/go/service-language.md)
[shared/go/layers.md](../shared/go/layers.md)
[shared/go/service-errors.md](../shared/go/service-errors.md)
- FIN-225 uses tagged contracts/gen/go v0.5.0. Permission to repeat the original RPC is chosen at the
  actual usecase/refusal phase, independently of HTTP/gRPC status, reason, text and severity. Preserve
  that explicit advice when mapping the domain error with finerr.WithRequestRetryInfo; do not reuse
  callback advice after an uncertain COMMIT or infer permission from a saved UUID/cache result.
  Unknown permission stays absent; BFF combines it with safety of the entire REST request.
  Nested failed-result Status uses finerr.NewResultStatus/DecodeResultStatus and stays separate from
  transport failure and new-operation permission. Never add a business RPC, reason allowlist or
  fallback action to this template merely to demonstrate the common mechanism. See docs/server.md.
[shared/go/identity.md](../shared/go/identity.md)
- Constraint errors (FIN-195): go-postgres owns the transaction mechanism. Adapters define one
  operation-specific mapper on the outer RunMapped, matching both SQLSTATE and constraint name;
  usecases see only domain errors and translate them with finerr per the method contract. Never
  install a global mapping or parse pgconn in a usecase. Deferred errors are mapped at actual COMMIT;
  nested work uses Run, not another mapper. Unknown violations remain INTERNAL. Never copy PgError.Detail
  or wrap the raw PgError into a domain error. See docs/migrations.md and mapping_example_test.go.
- Database: SQL with parameters only (`$1`), table and column names are constants. A usecase opens the transaction
  with `db.Run`; repositories take `db.Writer(ctx)` / `db.Reader(ctx)`; no calls to other services inside `Run`.
  Migrations follow `docs/migrations.md` (two releases for an incompatible change, `CONCURRENTLY` alone in a file).
[shared/go/sql-construction.md](../shared/go/sql-construction.md)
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
- Clients of other services: `client.Dial` with `Retry` listing only reads and methods idempotent by construction;
  the context carries the deadline.
[shared/go/service-time.md](../shared/go/service-time.md)
[shared/go/money.md](../shared/go/money.md)

## Tests

[shared/tests/service-scope.md](../shared/tests/service-scope.md)
- **Integration tests — all new functionality.** Every new or changed behaviour is tested against its real
  dependencies: repositories, migrations, transactions and locks against PostgreSQL (service internal/testdb
  selecting PG18, public migratetest.DSN(t, adminDSN) creating a database), not mocks of pgx — the SQL itself is what is tested; clients of other services against a fake gRPC server on bufconn
  (retries, deadlines, metadata); jobs and the outbox through a real run. Every migration passes up → down → up
  (`migrations/migrations_test.go`).
[shared/tests/service-api.md](../shared/tests/service-api.md)

Also:

[shared/tests/service-bug-fixes.md](../shared/tests/service-bug-fixes.md)
- Each suite independently requires at least 80% Go statements of the entire module (FIN-238), checked by
  pinned `go-test-coverage v2.23.0`. The owner's accepted rounding permits 79.95% to display/pass as 80.0%.
  Unit, integration and API instrument the identical `./...`, including generated code and `.go` test helpers;
  no exclusions or coverage-ignore annotations. Combined is an informational union, never a substitute.
- A fresh template without service SQL still runs its migration test on PostgreSQL: assert clean version zero and no application tables, rather than skipping or adding dummy SQL. Nonempty service/library runner fixtures retain their up/down/up integration coverage.
- Name every test `TestUnit…`, `TestIntegration…` or `TestAPI…` by its actual dependencies, and every fuzz target
  `FuzzUnit…`, `FuzzIntegration…` or `FuzzAPI…` (its seed corpus runs in that suite). `make test-names` rejects
  any other `Test`/`Fuzz` name and any `Example…`: a service has no public Go API, and an example cannot carry a
  suite prefix, so it would run outside all three suites. Existing tests are retained in exactly one suite. Direct handler/interceptor calls on fakes are unit, transport/client and actual
  jobs are integration, and full service assembly through the public gRPC API is API. Template API checks health
  and refusal of unknown methods; it is not evidence of a business RPC implementation.
- The pinned shared `common/scripts/quality.py` checks Go JSON execution evidence: at least one passing Test and no skipped or
  failed tests; packages with no tests are allowed. It rejects missing/empty/header-only/zero-statement profiles.
  This is an input guard, not a coverage parser or calculator. `CI=true` makes unavailable PostgreSQL fail.

## Checks

CI (table in `README.md`): `go mod tidy` clean, `go vet`, `go test -race` with PostgreSQL 18 in Docker and three independent total80 statements gates,
golangci-lint, image build, and on PRs the migration checks (existing files unchanged, squawk on new ones). Run
`make test` (or `make cover`) and `make lint` before pushing.

[shared/checks/service-scripts.md](../shared/checks/service-scripts.md)

`make collect-unit`, `collect-integration`, `collect-api` each run `go test -json -race -count=1 -timeout=8m`
over `./...` with `-coverpkg=./...` and a suite-specific name selector (`^(Test|Fuzz)<Suite>`). `unit.out`, `integration.out`, `api.out`
share one production-code denominator. `make check-<suite>` validates execution/profile evidence and invokes
pinned `go-test-coverage`; `make cover-<suite>` collects then checks. `make cover` collects all three and checks
all thresholds. `make cover-combined` merges existing profiles using the tool's comma-separated profile option.
The existing required CI job `go` fails if any collection or gate fails; low coverage is never continue-on-error
at job level. The linked private broker run summary and coverage artifact expose all three profiles, JSON execution logs, tool reports
and breakdowns. No PR write permission is needed; fork PRs fail closed before private execution. Coverage/inventory regressions and threshold rounding live in the pinned source's
common/tests/test_quality.py and run in source CI. Local Python tests check consumer wiring (Python 3.11+).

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

The criterion is not a percentage of lines but whether the use cases of the changed functionality are covered; the
three independent total80 statements targets in Tests is the author's minimum, and meeting it does not settle this check. For
each behaviour the PR adds or changes:

[shared/review/service-use-cases.md](../shared/review/service-use-cases.md)

### Checklist

[shared/review/service-checklist.md](../shared/review/service-checklist.md)
- A new client-facing error goes through `finerr`; a new reason or metadata key exists in `contracts` first.
[shared/review/object-access.md](../shared/review/object-access.md)
[shared/review/service-migrations.md](../shared/review/service-migrations.md)
- A new metric has bounded labels and is listed in `docs/server.md`; a new setting is declared in `Vars` and the
  tables of `docs/config.md` are regenerated, not edited by hand.
- All three suites execute without skips and independently meet total80; uncovered reachable behaviours remain review findings.

## Renovate automation

[shared/renovate/required-check.md](../shared/renovate/required-check.md)

[shared/renovate/automation.md](../shared/renovate/automation.md)

## Stage artifacts (FIN-148)

`scripts/stage_artifact.py` extracts the binary from the smoke-tested image; `docs/stage-artifacts.md` describes provenance, checks and retention. Keep the shared source Python tests, thin local wrapper and private broker image job in sync. Artifacts stay in private infra; the source relay exposes only verified status and the broker link. Artifacts do not authorize deployment; only a successful main push CI is eligible for stage. GHCR/production delivery is still pending.


## Shared Go CI (FIN-372)

FIN-517: this pilot uses `shared-remote-ci.yml@main`. The source relay executes only trusted
shared code, without checking out the service; `RENOVATE_POLICY_TOKEN`, passed as `CI_BROKER_TOKEN`,
dispatches and polls the private `fin-assist/infra` broker. `GO_MODULES_TOKEN` checks out the trusted
go-ci source; broker API access uses only `CI_BROKER_TOKEN`.
Private dependencies are prepared in infra; separate execution jobs receive no cross-repository
credentials. Source CI never uploads the private source/cache, image or coverage artifacts.
Required GitHub Actions checks retain `go`, `lint`, `image` and PR-only `migrations`; each requires
successful relay execution, accepted broker evidence, the current source `run_attempt` and its
specific successful result. Rerun all jobs when the attempt changes. Fork PRs fail closed before
receiving secrets or private inputs. The private-inputs producer is removed from this repository.

The broker allowlist currently admits only this template. Register each new consumer and private
dependency in reviewed infra/source changes before using it. Public service readers do not receive
private dependency access. Before a visibility change, separately remove historical source Actions
artifacts/cache containing private inputs or binaries; changing this workflow does not remove them.
To repeat a run locally, set `FINASSIST_CI_REVISION` to its reported source SHA.

[shared/ci/lint.md](../shared/ci/lint.md)

The service template is a consumer only. Shared workflows/configs/tests live in fin-assist/go-ci; do not copy them back here. A revert in go-ci restores the previous shared behavior for subsequent runs.

## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)

[shared/ci/service-tooling.md](../shared/ci/service-tooling.md)
