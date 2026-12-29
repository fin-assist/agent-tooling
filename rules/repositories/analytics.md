<!-- GitHub repository 1424431053 at 66dfb32ae6101c0afb4adb8b7e6c037447b26a02 -->
# Instructions for code agents

The Go service `analytics` of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank, operations,
analytics, LLM assistant): it stores the ready personal metrics `bank-statement-data` sends and builds the Analytics
screen from them. FIN-416/420 additionally composes a regular-payment update solely from the verified BSD
MetricProjection supplied by BFF; Apply commits only its marker, never a financial snapshot or overlay.
It does not reaggregate operations or choose financial bases/thresholds: only the display
quantities of `docs/calc.md` 1/5/10 and `docs/api.md` 6.1 are derived from persisted aggregates
(monthly balance shares, textual comparisons/ratios, the collapsed payment remainder). Made from
`fin-assist/go-service-template`. This file is the orientation
map: read it and `README.md` first, then open only what the task touches.

[Go service documentation](../shared.md#go-service-documentation)

[Go service staging](../shared.md#go-service-staging)

## Where things are decided

- Contracts: `fin-assist/contracts` — `docs/api.md` (REST), `docs/grpc-api.md` (services, call models, metadata,
  errors, idempotency, outbox, transport), `docs/calc.md` (calculations), `proto/`. The service imports the generated
  module `github.com/fin-assist/contracts/gen/go` (messages, gRPC, `finerr`) at a tag `gen/go/vX.Y.Z`. A service
  never defines its own `.proto`, error codes or REST fields: a change goes to `contracts` first (its own FIN issue
  and PR), then the service bumps the module.
- Shared code: Go libraries made from `fin-assist/go-library-template` (FIN-118) — `go-identity`, `go-idempotency`,
  `go-outbox`, `go-tombstone`; infrastructure uses `go-grpc` v0.3.0, `go-migrate` v0.1.1, `go-worker` v0.1.0 and
  `go-postgres` v0.7.0 (FIN-257). The service imports needed libraries at tagged versions and wires
  them in `internal/app` by the «Внедрение» section of their README; versions and compatibility — `docs/releasing.md`
  of the library template.
  Code that more than one service needs goes into a library (its own FIN issue), not into a copy here.
- Architecture, MVP scope, product decisions: Confluence PF (https://finassist.atlassian.net/wiki/spaces/PF),
  «Архитектура» (including «Миграции и доступ к БД» and «Репозитории и структура кода»). When the docs here and the
  contracts differ, the contracts and the owner's latest decision win; say so in the PR.
- Every change goes through a YouTrack issue (`FIN-<n>`, finassist.youtrack.cloud) referenced in the PR.
- Mismatches between the contracts, Confluence and this repository are expected. Resolve them in favour of the
  contracts and the owner's latest decision, say so in the PR, and propose (not impose) engineering changes; keep them
  non-radical. The owner writes backend code himself and is strong in PostgreSQL: schemas and queries are proposed
  with arguments, not decided for him.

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

### Stack

Versions are in `go.mod` (Go toolchain included), `.github/workflows/ci.yml` and `common/versions.json` in the pinned shared CI source (golangci-lint), `compose.yaml`
and `testdb.DefaultImage` (PostgreSQL). Main pieces: grpc-go, protobuf, protovalidate, pgx v5, golang-migrate,
prometheus client_golang, testcontainers-go, squawk; the fin-assist libraries above. A new dependency is named in
the PR with why it is needed.

FIN-369 persists bounded open source revisions in nullable JSONB on state and period headers. Automated tests verify that private JSONB envelopes bind revisions to the row's `calc_version`, store integer revisions and distinguish null from known zero (FIN-888). Newer user headers/removal markers invalidate state proof once per coherent read, including rollback/rollforward. Legacy metadata stays unknown; state revisions are the producer's final inventory completion proof (cleared and ACKed before parts, restored only after every part/removal ACK), independently of the user-action flag. GetAnalytics intersects the selected header with the used screen state; ListPeriods intersects the headers its existing mode selection actually reads with that state. Domain validation and DTO conversion refuse invalid revisions before writing with the existing bare internal ingest error. See docs/schema.md, «Ревизии исходных данных».

## Build in an agent container

- Go: the toolchain from `go.mod` is downloaded by `GOTOOLCHAIN=auto` (the default) on the first `go` command.
- `fin-assist/*` modules come from git, not the proxy: `GOPRIVATE=github.com/fin-assist/*` (set by `Makefile`; export
  it for plain `go` commands).
- Docker is usually absent in an agent container, so testcontainers cannot start PostgreSQL. Run a local server and
  point the tests at it: `TEST_DATABASE_URL='postgres://postgres@localhost:<port>/postgres?sslmode=disable' make test`.
  Without either, integration tests are skipped locally and fail in CI (`CI` set) — a skip is not a pass.
- `make lint` runs the pinned golangci-lint through `go run`; no separate install.
- `make cover` (or `go test -coverpkg=./... -coverprofile=cover.out ./...`) needs the `covdata` tool, which a
  toolchain downloaded by `GOTOOLCHAIN` lacks ("no such tool covdata"): build it once with
  `T=$(go env GOTOOLDIR); chmod u+w "$T"; go build -o "$T/covdata" cmd/covdata`.
- The image needs Docker; without it say in the PR that the image was built only by the CI job `image`.
- A local `serve` for a smoke check: `ENV=dev AUTH_MODE=insecure-dev SERVICE_NAME=analytics DB_PRIMARY_DSN=… make run`;
  `/readyz` on `HTTP_ADDR` requires PostgreSQL and fresh user keys in verify mode, plus fresh Kubernetes keys in prod.

[Go service principles](../shared.md#go-service-principles)

## Writing code

- **Repeated literals (FIN-421):** in Go code, all literals used in multiple places must be constants. If a literal is
  used across layers, place its constant at the domain level; if used only within one layer, place it at that
  layer. This owner rule includes technical values; it is not an exception for config or transport. Domain-level
  constants carry values only and must not import outer-layer behavior. In layered services the domain level is
  `internal/domain`; in a flat library it is the library's model/contract package. If no domain package exists,
  introduce only the concrete value's domain owner when an actual cross-layer use requires it, not an empty
  layer in advance. Different meanings get separate named constants even when their values coincide.
  Tests keep independent expected constants derived from the contract, not aliases of the production constant,
  so an accidental production-value change still fails. Generated output is changed through its source.
  Review applies this rule to new and changed code; it does not demand refactoring unrelated existing
  literals, and the existing codebase is not claimed to satisfy it.

- Code, comments, identifiers, commit messages — English. `docs/*.md`, `README.md`, PR title and description —
  Russian. Comments where the logic is not obvious; a doc comment on every exported identifier.
  Exception: `COMMENT ON TABLE` and `COMMENT ON COLUMN` in migrations are Russian, one for every table and
  column (owner's request, FIN-113; `docs/migrations.md`, «Описания таблиц и столбцов»).
- Layers: `domain` ← `<feature>` ← adapters ← `cmd`. A usecase declares the interface it needs (consumer side) and
  never imports an adapter, pgx or gRPC; a handler converts messages and calls a usecase; `wire()` connects them.
- Errors to callers: only `finerr` constructors (`finerr.NotFound()`, `finerr.LimitExceeded(resetsAt)`).
  `status.Error`, `status.New`, `errdetails.ErrorInfo` are forbidden by the linter; an internal refusal is a bare
  code through `bare()` in the server package. A new client reaction needs a new code in `contracts` first. A
  handler may return a `finerr` error wrapped with `%w` or any other error: the interceptor sends the caller the
  unwrapped status or a bare `INTERNAL` (`CANCELLED` / `DEADLINE_EXCEEDED` for context errors) and logs the
  original, so no text of a wrapped error leaves the process (the tagged `go-grpc/server` contract linked from `docs/server.md`).
- Identity: the user of a user call is `reqctx.UserID(ctx)` (the verified `sub`), never a request field; a system
  call takes `user_id` from the request. Every new method gets its row in `AccessPolicy()`, copied from
  grpc-api.md 3.3; the server does not start without it.
- **SQL construction:** write fixed-structure queries as plain SQL with parameters (`$1`, `$2`, … for
  PostgreSQL). Use [Squirrel](https://github.com/Masterminds/squirrel) (`github.com/Masterminds/squirrel`) only
  when assembling a query dynamically, such as optional predicates or varying column lists. Changing argument
  values alone does not make a query dynamic. This limited use is an approved exception to "standard library
  first". Parameterize values; keep identifiers and structural fragments constant or from an explicit allowlist.
  Use `PlaceholderFormat(sq.Dollar)` for PostgreSQL builders. If a dynamic query cannot be expressed by the
  builder, explain the limitation beside its manual construction and preserve parameterization.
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
- Time: "now" in business logic comes from an injected clock (`func() time.Time` or an interface passed by `wire()`),
  never `time.Now()` inside a usecase or repository query: tests pin the date, and month and year boundaries must be
  testable. Calendar days and months are computed in the user's profile time zone (grpc-api.md 8), never in
  `time.Local` or the server's zone; `now()` in SQL only for technical columns (`created_at`, outbox schedule).
  Durations for metrics and timeouts may use `time.Now()` / `time.Since`.
- Money: integer minor units (`int64`, `_minor`), never floats; the sign follows the contract.
- Tolerance of what the service does not know yet: an enum value of another service it does not know (newer
  producer) follows the rule of that field in grpc-api.md 8 — hide the field or fail the call with an alert — never
  a panic or a silent default that changes meaning; an unknown field is ignored (protobuf does it). A new enum
  value or error metadata key follows the rollout order of grpc-api.md 5.1 and 8.
- Dev-only hooks — `AUTH_MODE=insecure-dev`, dev verifiers and tokens, reflection, test helpers — stay unreachable
  outside `ENV=dev`: config rejects them, and code must not add another way around it.
- Logs: `slog` `*Context` methods; no tokens, DSNs, statement contents or assistant dialogue in logs or errors.
  The debug log of a request masks `token` fields and clears every `bytes` field; other personal data in a
  request is logged at `debug` as is. Metric labels: bounded values only — never `user_id`, an operation ID or
  free text.
- Document in moderation: a doc comment on exported identifiers of packages others use, comments where the logic is
  not obvious (accounting rules, idempotency, locks, transaction boundaries), not on every function.

## Tests

Business suite boundaries are independent: integration calls domain services/adapters with real
PostgreSQL transactions/repositories. Full-assembly scenarios using generated public gRPC clients
belong to API only; duplicating their helper under an integration name does not establish an
integration suite or its coverage threshold.

Every change comes with its automated tests in the same PR — not in a follow-up. Three levels, each mandatory:

- **Unit tests — all new code.** Every new or changed function or method with logic (domain rules, usecases,
  mappers, validation, config, helpers, interceptors) has unit tests in its package: no database, no network, fakes
  of the interfaces the code declares. Cover the main path and branches whose behavior is not verified
  by other tests. Errors already covered by integration or API tests need no duplicate unit test.
- **Integration tests — all new functionality.** Every new or changed behaviour is tested against its real
  dependencies: repositories, migrations, transactions and locks against PostgreSQL (`testdb.DSN`), not mocks of
  pgx — the SQL itself is what is tested; clients of other services against a fake gRPC server on bufconn
  (retries, deadlines, metadata); jobs and the outbox through a real run. Every migration passes up → down → up
  (`migrations/migrations_test.go`).
- **API tests — all new functionality.** Every new or changed RPC is tested through the service's API as a caller
  sees it: `apitest.Start(t)` runs the whole assembly (`internal/app`: interceptors, access table, handlers,
  PostgreSQL with migrations) and the test calls it with the generated client as `bank-bff` (`apitest.User`) or
  another service (`apitest.Caller`). Assert the status code, `ErrorInfo.reason` (`apitest.Reason`) and metadata, and
  the response fields against the contract — not the message text. Cover the main path, every error the contract
  lists for the method, a foreign caller, another user's object and a deleted user.
- **API tests in `bank-bff` — every REST endpoint.** `bank-bff` is covered by API tests too, at its own API — the
  REST of `openapi.yaml` the mobile client calls: a real HTTP request to the `bank-bff` handler (`httptest`), the
  services behind it played by fake gRPC servers on bufconn that answer with success and with each registry error.
  Every response is validated against `openapi.yaml` (kin-openapi), and the test asserts the HTTP status,
  `error.code`, `details[]`, headers (`Retry-After`, `Idempotency-Key` handling) and SSE events — the main path, every
  error `docs/api.md` lists for the endpoint (including the translation of each `reason` by `finerr.ToREST` and an
  unknown one into 500), a missing or bad token, a missing `Idempotency-Key`, a body that fails the schema, an
  unsupported client version. Every operation of `openapi.yaml` that `bank-bff` serves has at least one API test.

Also:

- A bug fix comes with a test that fails without the fix and reproduces the reported case, at the lowest level that
  shows it, plus an API test when the caller saw the bug.
- Security-relevant behaviour (foreign caller, another user's object, deleted user, consent gates, hostile input)
  has negative tests: what must not happen is asserted — the handler did not run, no row was written, nothing leaked.
- Tests assert behaviour; a test that only executes lines or asserts on a fake it set up itself is not coverage.
  Run with `-race`; no sleeps for synchronisation — wait on a channel or a condition with a deadline.
- The measurable gate is at least 80% of all production-code statements for each of unit, integration and API
  separately (`make cover`, README and `docs/testing.md`). Combined coverage cannot compensate for a failing suite.
  Name every test `TestUnit…`, `TestIntegration…` or `TestAPI…` and every fuzz target `FuzzUnit…`, `FuzzIntegration…`
  or `FuzzAPI…` (its seed corpus runs in that suite); classify it by its actual dependencies and assembly.
  `make test-names` and CI reject unclassified Test/Fuzz names and any `Example…` (it would run outside all three
  suites) using native `go test -race -list` (FIN-290); every collect target requires this classification first.

## Checks

CI (table in `README.md`): `go mod tidy` clean, `go vet`, `go test -race` with PostgreSQL 18 in Docker and three independent statements coverage gates,
golangci-lint, image build, and on PRs the migration checks (existing files unchanged, squawk on new ones). Run
`make lint` before pushing.

`make test` and CI also run the Python script tests and check CHANGELOG format. Service releases follow
`docs/releasing.md`: prepare a dated version section in a reviewed PR, wait for post-merge CI, then the owner
pushes the tag. Agents never create, move or delete version tags. Release publishes GitHub metadata only;
image publication and deployment remain separate. Existing releases are preserved after validating the tag.

### Coverage reports (FIN-238)

Use native Go profiles and the CI-pinned `go-test-coverage`. All three suites use `-race -count=1 -timeout=8m`
and `-coverpkg=./...` with the same whole-module denominator and no production-file exclusions. Generated code and
non-test `internal/app/apitest`/`internal/testdb` helpers remain included. Each suite must execute tests with no failures/skipped tests;
missing, empty, header-only and zero-statement profiles fail before the percentage tool runs. PostgreSQL is mandatory
(`CI=true`). The tool merges profiles for the supplemental combined result and rounds to one decimal before gating.
No custom percentage parser or changed-line calculation. Private infra reports unit/integration/api/combined and stores the
profiles, execution evidence and native tool reports. Open its exact run through the source relay summary. Fork PRs cannot post comments. See `docs/testing.md` for the
honest baseline and the absent business API; configuring gates does not satisfy the unfinished service criteria.

[Go service workflow](../shared.md#go-service-workflow)

[Local tests and reviewers](../shared.md#local-tests-and-reviewers)

[Go service review requests](../shared.md#go-service-review-requests)

## Code Review Rules

[Shared review rules](../shared.md#shared-review-rules)

[PostgreSQL review](../shared.md#postgresql-review)

[Go constants in review](../shared.md#go-constants-in-review)

### Existing mandatory review passes

Apply `Code Review Rules`. Two areas get a
dedicated pass on every PR: Security and Tests.

### General

- Write all review comments in Russian (summary and inline). Identifiers and quotes stay as they are.
- Report only verified problems with a concrete failure scenario: which caller, request or data, what goes wrong.
  Skip style nits, naming preferences and wording of comments and docs unless the text misstates the behaviour.
- Weigh findings by the priorities of «Principles»: missing tests first, then clarity, then security beyond the
  mandatory rules, then performance; a performance finding needs a measurement or an evident cost (an N+1, an
  unbounded load), not a guess.
- Post each finding as an inline comment on the changed line. The summary lists what was checked, with a
  «Безопасность» part and a «Тесты» part; «not affected» is a valid answer, with one line why.
- Check that the PR references its YouTrack issue and updates `README.md` and `docs/` when it changes
  what they describe.

### Security

The service handles a user's bank operations, phone number, statement files and assistant dialogue (personal data
under 152-ФЗ). A finding names what leaks or breaks and how a client, another user or a compromised service gets to
it. Check:

- Object access: every query by an object ID is scoped by the user (`WHERE user_id = $n` with the user from
  `reqctx.UserID` or the system call's `user_id`); another user's object gives `NOT_FOUND`, not its data or a
  different error that confirms it exists (IDOR / BOLA).
- Identity: the user never comes from a request field in a user call; a new method has its row in `AccessPolicy()`
  matching grpc-api.md 3.3 (callers and model); hints `x-client-ip`, `x-client-version`, `x-read-primary` are used
  only as the server package sets them; `x-client-version` never decides access or limits.
- Errors: client-facing errors only through `finerr`; `status.message`, `error` details and logs contain no SQL,
  stack traces, tokens, DSNs or other users' data; an internal refusal is a bare code.
- Secrets: tokens and DSNs only in headers, files or `*_FILE` variables, never in logs, metric labels, URLs or error
  texts; the masking list in `docs/server.md` covers new secret metadata or fields.
- SQL: parameters only; nothing from a request selects a table, column, `ORDER BY` fragment or file path.
- Untrusted input: bounds come from protovalidate annotations in `contracts`; a handler that reads a size, count or
  page relies on them or checks itself; long-running or costly work (file parsing, LLM, calls, SMS) has a limit
  and a deadline.
- Transactions: an effect and its idempotency record or outbox row are written in one `db.Run`; no external call
  inside `Run`; a deleted user's data is not written back (tombstone).
- Clients: no user token forwarded to another service; retries only for reads and idempotent methods.
- Consent: a service that sends user data to the LLM checks the assistant consent first; an account is created only
  after the personal data consent; revoking a consent or deleting the account removes data as the contract says.
- Dev and test hooks (`insecure-dev`, dev verifiers, reflection, fixtures) cannot be enabled in `stage` or `prod`.
- Statement files and other uploads: size, element count and nesting depth are bounded; OFX 2.x (XML) is parsed with
  DTD and external entities disabled; a hostile file ends in a handled error, not a panic, a hang or memory growth.
- Trust boundaries: limits, quotas and permissions are enforced here, never left to the client or to `bank-bff`
  alone; `x-client-version` never decides access.
- Secrets in the repository: no real keys, tokens or DSNs with passwords (compose uses throwaway local ones).
- New dependencies: flag a new library that gets network, storage or data access, so the owner decides on it.

### Tests

Check the independent suite boundaries in Tests; duplicated public RPC helpers do not count as integration coverage.

The criterion is whether the use cases of the changed functionality are covered; the independent 80% statements
gates in Tests are minimums, and meeting them does not settle this check. For
each behaviour the PR adds or changes:

1. List its use cases from the code, the contract and the issue: the main path; alternative paths; every error a
   caller can reach (validation, not found, another user's object, consent missing, limit exceeded, a peer
   `UNAVAILABLE`, a database error, a cancelled context or an expired deadline); boundary values (zero, negative and
   very large amounts, dates at day, month and year boundaries, time zones, empty and maximal lists, long texts);
   repeated and concurrent calls (an idempotent retry with the same key, two writers at once); a deleted user.
2. Map each case to the test that covers it. Check the three required levels for their distinct responsibilities.
   Report missing unit coverage of new logic, integration coverage of real dependencies or API coverage of the
   public contract. An error already verified at the appropriate level need not be repeated at another level.
3. Post a finding for an uncovered case only when it is reachable in the changed code and its behaviour is added or
   changed by the PR; name the concrete case and the layer that should cover it. The list in step 1 is a prompt, not
   a checklist to report item by item; a case not worth a test is fine when the PR says why.

Also check that a test would fail if its case broke, that a bug fix's test reproduces the reported case, that every
migration passes up → down → up (an irreversible step marked as `docs/migrations.md` says), and that
security-relevant behaviour has negative tests.

### Consistency

- Field meanings, error codes, limits and call models match `fin-assist/contracts`; a deviation is stated in the PR.
- Names follow the existing ones; no second way to do what a package here already does (transactions, clients,
  config, logging).
- No framework, ORM or DI container; a new third-party dependency where the standard library would do is a finding.
- SOLID: business rules outside usecases, an interface declared by its implementation instead of its consumer, a
  usecase importing an adapter, or a fake that behaves unlike the real implementation is a finding.
- Metric labels stay bounded; a new metric has a help text and is listed in `docs/server.md`.

### Checklist

- New code has unit tests; new functionality has integration tests and API tests (`apitest`), see Tests.
- In `bank-bff`, a new or changed REST endpoint has API tests over HTTP with responses validated against
  `openapi.yaml`.
- A new gRPC method has its row in `AccessPolicy()` matching grpc-api.md 3.3.
- A new client-facing error goes through `finerr`; a new reason or metadata key exists in `contracts` first.
- A new query by object ID is scoped by the user and has a test with another user's ID.
- A new effect with an idempotency record or an outbox row is written in one `db.Run`, and a retry test shows it is
  not applied twice.
- A new migration follows `docs/migrations.md` and passes squawk and up → down → up; it adds no `CHECK`, `EXCLUDE`,
  trigger, stored function or procedure, or domain with constraints (FIN-194; indexes, expression ones included, and
  generated columns are allowed), and the invariant it would have expressed is checked in code with a test.
- A new metric has bounded labels and is listed in `docs/server.md`; a new setting is declared in `Vars` and the
  tables of `docs/config.md` are regenerated, not edited by hand.
- Unit, integration and API each cover at least 80% of all production statements; combined does not replace a suite.
- Every test is selected by its suite prefix, actually runs and is not skipped; profile evidence is nonempty.

[Renovate for Go projects](../shared.md#renovate-for-go-projects)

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

FIN-524: `shared-remote-ci.yml@main` sends same-repository PR and main push identities to the private infra broker.
Keep the required go, lint, image and PR migrations gates and verify the current run attempt at each gate.
For same-repository PRs and main pushes, the trusted relay uses GO_MODULES_TOKEN only to check out the resolved
go-ci source, and CI_BROKER_TOKEN (existing RENOVATE_POLICY_TOKEN) to dispatch and poll infra. It never checks
out service code. Private dependencies are prepared in infra; execution runners receive no cross-repository credentials. Source CI publishes no
private cache, coverage or image artifacts. Re-run all jobs when retrying an incomplete relay attempt.
Add new private dependency repositories to the reviewed infra allowlist before changing Go manifests.
To repeat a run locally, set `FINASSIST_CI_REVISION` to its reported go-ci SHA.

Shared lint and script tests require Python 3.11+ with PyYAML.

`.finassist-ci.json` declares the lint profile and overrides. CI uses protected `go-ci/main` and records the resolved SHA for each run. `make lint`, `make fmt`, `make lint-config` and `make lint-migrations BASE_REF=origin/main` resolve that source with `scripts/common_ci.py`; generated linter configs live in ignored `.finassist-ci/generated/`. Do not restore copied root linter configs. Preserve coverage/test/API/security gates and the bank-statement-data-only smallint exception. Review and revert shared CI changes in go-ci PRs. Details: https://github.com/fin-assist/go-ci/blob/main/docs/shared-go-ci.md.



FIN-391: GetAnalytics and ListPeriods use the canonical validation helper in grpc/metrics/analytics.go; BadRequest violations require a non-empty INVALID_FORMAT reason for finerr.ToREST. Incompatible coarse keys remain invalid; client navigation selects its own exact key.

FIN-411: rolling_year/rolling_quarter (PeriodType5/6) use a rolling periodSelection alongside calendarSelection/allTimeSelection, with coverage-anchored calendar clamping; internal/domain/civil.go resolves first-real IANA boundaries for midnight gaps/repeats and skipped dates. Persist MonthlyPoint.calculation_range in existing metric details; render it as the point range and navigate by the full calendar month key. Missing/mismatched delivery is unavailable, not uncovered zero. Rolling ListPeriods reads state and both available headers in one SQL snapshot, selecting the first matching range (WITHOUT-first among matching headers); pure domain RollingPeriods shares RollingRange/TimeRange.SameBounds with screen selection. State ingest rejects a data_to that is not the first real profile civil-day instant via ValidateIngest. Cover legacy state invariants in automated tests (FIN-888). See docs/server.md and docs/schema.md; no schema migration or operation reaggregation.

## FIN-416 runtime boundaries

Released contracts gen/go v0.12.0 add block help tags and order (FIN-501/503). v0.11.0 introduced MarkRecalculating, ApplyRegularPaymentDismissal, GetChartPage, help_text
and source time_zone. Changes usecase owns the local marker/composition transaction and tombstone guard;
gRPC regular_projection.go validates the bounded supplied payload before any effect. No BSD client, own regular
baseline, overlay, retired-through state or extra final protocol belongs here. Chart pages and GetAnalytics read
primary in coherent read-only transactions. Pagination stays stateless and never writes or cleans up rows.
Under FIN-881, `chart_limit` selects 1–60 months for the embedded chart. `GetChartPage` counts `offset`
from the newest covered month and returns up to `limit` months in chronological order. A supplied
`revision` must match the same user's history, transfer mode and time zone. Page parameters never
supply SQL identity or grant access. New chart pages omit totals, `page.previous` and `page.next`.
Requests without `chart_limit` in 6.1 and legacy requests in 6.4 retain the old fields and errors
until retirement under FIN-881.
period_snapshot.time_zone is captured from its own ingest batch.
See docs/server.md and docs/schema.md for invariants and rollout. The separate FIN-416 copy PR owns balance
caption/annual forecast title; do not fold unrelated copy changes into this runtime increment.

[Renovate configuration](../shared.md#renovate-configuration)

[Go service tooling](../shared.md#go-service-tooling)
