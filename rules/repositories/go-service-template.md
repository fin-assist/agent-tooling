<!-- GitHub repository 1424426113 at 0e521fa54f29a9b34d74c3ed5855e6f615e5d7d2 -->
# Instructions for code agents

A Go service of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank, operations, analytics, LLM
assistant), made from `fin-assist/go-service-template`. Read by Claude Code (through `CLAUDE.md`) and by Codex. This
file is the orientation map: read it and `README.md` first, then open only what the task touches.

[Go service documentation](../shared.md#go-service-documentation)

## Where things are decided

- Contracts: `fin-assist/contracts` — `docs/api.md` (REST), `docs/grpc-api.md` (services, call models, metadata,
  errors, idempotency, outbox, transport), `docs/calc.md` (calculations), `proto/`. The service imports the generated
  module `github.com/fin-assist/contracts/gen/go` (messages, gRPC, `finerr`) at a tag `gen/go/vX.Y.Z`. A service
  never defines its own `.proto`, error codes or REST fields: a change goes to `contracts` first (its own FIN issue
  and PR), then the service bumps the module.
- Shared code: Go libraries made from `fin-assist/go-library-template` (FIN-118) — `go-identity`, `go-idempotency`,
  `go-outbox`, `go-tombstone`, `go-postgres` (FIN-195/FIN-253), `go-grpc`, `go-migrate`, `go-worker` (FIN-246).
  The service imports them at tagged versions and wires them in `internal/app` by the
  «Внедрение» section of their README; versions and compatibility — `docs/releasing.md` of the library template.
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

Versions are in `go.mod` (Go toolchain included), `.github/workflows/ci.yml` and `common/versions.json` in the pinned shared CI source (golangci-lint), `compose.yaml`
and `internal/testdb.DefaultImage` (PostgreSQL). Main pieces: grpc-go, protobuf, protovalidate, pgx v5, golang-migrate,
prometheus client_golang, testcontainers-go, squawk; the fin-assist libraries above. A new dependency is named in
the PR with why it is needed.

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
- Every test or lint run gets a timeout (`timeout 600 make test` or the tool's own): a hung run blocks the session.
- A local `serve` for a smoke check: `ENV=dev AUTH_MODE=insecure-dev SERVICE_NAME=service DB_PRIMARY_DSN=… make run`;
  `/readyz` on `HTTP_ADDR` answers when the database does.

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
- Layers: `domain` ← `<feature>` ← adapters ← `cmd`. A usecase declares the interface it needs (consumer side) and
  never imports an adapter, pgx or gRPC; a handler converts messages and calls a usecase; `wire()` connects them.
- Errors to callers: only `finerr` constructors (`finerr.NotFound()`, `finerr.LimitExceeded(resetsAt)`).
  `status.Error`, `status.New`, `errdetails.ErrorInfo` are forbidden by the linter; an internal refusal is a bare
  code through `bare()` in the server package. A new client reaction needs a new code in `contracts` first. A
  handler may return a `finerr` error wrapped with `%w` or any other error: the interceptor sends the caller the
  unwrapped status or a bare `INTERNAL` (`CANCELLED` / `DEADLINE_EXCEEDED` for context errors) and logs the
  original, so no text of a wrapped error leaves the process (the tagged `go-grpc/server` contract linked from `docs/server.md`).
- FIN-225 uses tagged contracts/gen/go v0.5.0. Permission to repeat the original RPC is chosen at the
  actual usecase/refusal phase, independently of HTTP/gRPC status, reason, text and severity. Preserve
  that explicit advice when mapping the domain error with finerr.WithRequestRetryInfo; do not reuse
  callback advice after an uncertain COMMIT or infer permission from a saved UUID/cache result.
  Unknown permission stays absent; BFF combines it with safety of the entire REST request.
  Nested failed-result Status uses finerr.NewResultStatus/DecodeResultStatus and stays separate from
  transport failure and new-operation permission. Never add a business RPC, reason allowlist or
  fallback action to this template merely to demonstrate the common mechanism. See docs/server.md.
- Identity: the user of a user call is `reqctx.UserID(ctx)` (the verified `sub`), never a request field; a system
  call takes `user_id` from the request. Every new method gets its row in `AccessPolicy()`, copied from
  grpc-api.md 3.3; the server does not start without it.
- Constraint errors (FIN-195): go-postgres owns the transaction mechanism. Adapters define one
  operation-specific mapper on the outer RunMapped, matching both SQLSTATE and constraint name;
  usecases see only domain errors and translate them with finerr per the method contract. Never
  install a global mapping or parse pgconn in a usecase. Deferred errors are mapped at actual COMMIT;
  nested work uses Run, not another mapper. Unknown violations remain INTERNAL. Never copy PgError.Detail
  or wrap the raw PgError into a domain error. See docs/migrations.md and mapping_example_test.go.
- Database: SQL with parameters only (`$1`), table and column names are constants. A usecase opens the transaction
  with `db.Run`; repositories take `db.Writer(ctx)` / `db.Reader(ctx)`; no calls to other services inside `Run`.
  Migrations follow `docs/migrations.md` (two releases for an incompatible change, `CONCURRENTLY` alone in a file).
- **SQL construction:** write fixed-structure queries as plain SQL with parameters (`$1`, `$2`, … for
  PostgreSQL). Use [Squirrel](https://github.com/Masterminds/squirrel) (`github.com/Masterminds/squirrel`) only
  when assembling a query dynamically, such as optional predicates or varying column lists. Changing argument
  values alone does not make a query dynamic. This limited use is an approved exception to "standard library
  first". Parameterize values; keep identifiers and structural fragments constant or from an explicit allowlist.
  Use `PlaceholderFormat(sq.Dollar)` for PostgreSQL builders. If a dynamic query cannot be expressed by the
  builder, explain the limitation beside its manual construction and preserve parameterization.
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

Every change comes with its automated tests in the same PR — not in a follow-up. Three levels, each mandatory:

- **Unit tests — all new code.** Every new or changed function or method with logic (domain rules, usecases,
  mappers, validation, config, helpers, interceptors) has unit tests in its package: no database, no network, fakes
  of the interfaces the code declares; the main path and every branch and error the code handles.
- **Integration tests — all new functionality.** Every new or changed behaviour is tested against its real
  dependencies: repositories, migrations, transactions and locks against PostgreSQL (service internal/testdb
  selecting PG18, public migratetest.DSN(t, adminDSN) creating a database), not mocks of pgx — the SQL itself is what is tested; clients of other services against a fake gRPC server on bufconn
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

`make test` and CI also run the Python script tests and check CHANGELOG format. Service releases follow
`docs/releasing.md`: prepare a dated version section in a reviewed PR, wait for post-merge CI, then the owner
pushes the tag. Agents never create, move or delete version tags. Release publishes GitHub metadata only;
image publication and deployment remain separate. Existing releases are preserved after validating the tag.

### Coverage reports (FIN-238)

`make collect-unit`, `collect-integration`, `collect-api` each run `go test -json -race -count=1 -timeout=8m`
over `./...` with `-coverpkg=./...` and a suite-specific name selector (`^(Test|Fuzz)<Suite>`). `unit.out`, `integration.out`, `api.out`
share one production-code denominator. `make check-<suite>` validates execution/profile evidence and invokes
pinned `go-test-coverage`; `make cover-<suite>` collects then checks. `make cover` collects all three and checks
all thresholds. `make cover-combined` merges existing profiles using the tool's comma-separated profile option.
The existing required CI job `go` fails if any collection or gate fails; low coverage is never continue-on-error
at job level. The linked private broker run summary and coverage artifact expose all three profiles, JSON execution logs, tool reports
and breakdowns. No PR write permission is needed; fork PRs fail closed before private execution. Coverage/inventory regressions and threshold rounding live in the pinned source's
common/tests/test_quality.py and run in source CI. Local Python tests check consumer wiring (Python 3.11+).

[Go service workflow](../shared.md#go-service-workflow)
[Go service review requests](../shared.md#go-service-review-requests)
[Review follow-up](../shared.md#review-follow-up)

## Code Review Rules

[Review skill selection](../shared.md#review-skill-selection)

[PostgreSQL review](../shared.md#postgresql-review)

[Mandatory review safeguards](../shared.md#mandatory-review-safeguards)

[Go constants in review](../shared.md#go-constants-in-review)

### Existing mandatory review passes

Read by `@claude` (through `CLAUDE.md`) and by the Codex integration, which looks for the `Code Review Rules` heading. Two areas get a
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
- Check that the PR references its YouTrack issue and updates `README.md`, this file and `docs/` when it changes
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

The criterion is not a percentage of lines but whether the use cases of the changed functionality are covered; the
three independent total80 statements targets in Tests is the author's minimum, and meeting it does not settle this check. For
each behaviour the PR adds or changes:

1. List its use cases from the code, the contract and the issue: the main path; alternative paths; every error a
   caller can reach (validation, not found, another user's object, consent missing, limit exceeded, a peer
   `UNAVAILABLE`, a database error, a cancelled context or an expired deadline); boundary values (zero, negative and
   very large amounts, dates at day, month and year boundaries, time zones, empty and maximal lists, long texts);
   repeated and concurrent calls (an idempotent retry with the same key, two writers at once); a deleted user.
2. Map each case to the test that covers it and check all three levels of Tests above: new code without a unit test,
   new functionality without an integration test or without an API test is a finding.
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
- All three suites execute without skips and independently meet total80; uncovered reachable behaviours remain review findings.

## Renovate automation

FIN-448: the controller requires exactly one App15368 binding for every configured required context
and explicit no-force/no-delete target protection before baseline writes. Conflicting or unknown PR
mergeability blocks retry claims, quarantine and close at entry and final freshness checks; known
nonconflicting blocked red CI may still receive its one retry. Preserve the stricter green merge guards.

FIN-211: dependency-only Renovate PRs may be merged/closed by the reviewed `renovate-policy.yml` controller, after exact-head required CI and bot-only commit checks. Ordinary PRs and release-to-main PRs still require the owner. Do not enable native automerge or bypass protections. Preserve base policy in `renovate-base.json` (schedules, groups, allowed versions and manual Go upgrades); generated target/version approvals live on the separate `renovate-policy` branch. Failed exact values are isolated for explicit Dashboard approval; new values keep their original groups. AndroidX/Compose and mixed groups never auto-merge. See `docs/renovate-policy.md` for credentials, safeguards, bootstrap and verification.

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

`.finassist-ci.json` declares the lint profile and overrides. CI uses protected `go-ci/main` and records the resolved SHA for each run. `make lint`, `make fmt`, `make lint-config` and `make lint-migrations BASE_REF=origin/main` resolve that source with `scripts/common_ci.py`; generated linter configs live in ignored `.finassist-ci/generated/`. Do not restore copied root linter configs. Preserve coverage/test/API/security gates and the bank-statement-data-only smallint exception. Review and revert shared CI changes in go-ci PRs. Details: https://github.com/fin-assist/go-ci/blob/main/docs/shared-go-ci.md.

The service template is a consumer only. Shared workflows/configs/tests live in fin-assist/go-ci; do not copy them back here. A revert in go-ci restores the previous shared behavior for subsequent runs.

[Renovate configuration](../shared.md#renovate-configuration)

[Go service tooling](../shared.md#go-service-tooling)
