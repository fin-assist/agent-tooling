# Instructions for code agents

The `tombstone` Go library of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank,
operations, analytics, LLM assistant), FIN-110, made from `fin-assist/go-library-template`. The Go services
(made from `fin-assist/go-service-template`) import it at a tagged version. Read by Claude Code (through
`CLAUDE.md`) and by Codex. This file is the orientation map: read it and `README.md` first, then open only what
the task touches.

## Keep this file current

[shared/documentation/libraries.md](../shared/documentation/libraries.md)

## Where things are decided

[shared/decisions/library-contracts.md](../shared/decisions/library-contracts.md)

## Repository map

| What | Where |
|---|---|
| Package documentation: what the library does, what it needs from the service | `doc.go` |
| Public API of the library | `tombstone.go`: Store, Guard/Purge/Deleted; `grpc.go`: unary/stream Interceptors, DeletionServer, metric |
| Implementation details | `internal/` |
| Migration source for the service runner (`Migrations`, `MigrationsName`, `MigrationsTable`) | `migrations.go`, `migrations/` |
| Usage and concurrent deletion/write tests | `integration_test.go` (real primary, service-owned transaction adapter, generated gRPC clients) |
| Public consumer composition with the published go-postgres.Manager | `fin244_manager*_test.go` (shared transaction, COMMIT/rollback, ownership, lock exclusion and pool cleanup) |
| PostgreSQL for tests, up → down → up check | `internal/pgtest/`: only server selection; databases, file rules and the walk delegate to the tagged `go-migrate` (`migratetest`, `migrate.Validate`, `migrate.Up`; FIN-319) |
| Integration guide for services | `README.md`, «Внедрение» (own gRPC chain or the go-grpc `server.Tombstones` adapter, «Сборка с go-grpc») |
| Versions, compatibility, releases, Renovate | `docs/releasing.md`, `CHANGELOG.md`, `.github/workflows/release.yml`, `renovate.json` |
| Native statements coverage, suite guards, changelog checks | `scripts/` |
| CI, lint | `.github/workflows/ci.yml`, `.github/workflows/private-ci-inputs.yml`, `.finassist-ci.json` (shared source and overrides), `Makefile` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

Versions are in `go.mod` (Go toolchain included), the pinned shared source `common/versions.json` (linters)
and `Makefile` / pinned `shared-api.yml` (matching gorelease pins), `internal/pgtest.DefaultImage` (PostgreSQL), `go-migrate` (test-only, FIN-319). The same pieces as the services where needed: pgx v5,
golang-migrate, grpc-go, protobuf, prometheus client_golang, testcontainers-go, squawk. A new dependency is named in
the PR with why it is needed: every service that imports the library inherits it.

[shared/build/go-toolchain.md](../shared/build/go-toolchain.md)
[shared/build/docker.md](../shared/build/docker.md)
- `make lint` and `make api` run the pinned tools through `go run`; no separate install.
[shared/build/python-dependencies.md](../shared/build/python-dependencies.md)
[shared/build/script-regressions.md](../shared/build/script-regressions.md)
[shared/build/library-coverage.md](../shared/build/library-coverage.md)
- Every test or lint run gets a timeout (`timeout 600 make test` or the tool's own): a hung run blocks the session.
[shared/build/local-library.md](../shared/build/local-library.md)

## Principles

The same priorities and rules as the services (`AGENTS.md` of `fin-assist/go-service-template`, «Principles»):

[shared/principles/priorities.md](../shared/principles/priorities.md)

[shared/principles/libraries.md](../shared/principles/libraries.md)

## Writing code

[shared/go/repeated-literals.md](../shared/go/repeated-literals.md)

[shared/go/library-language.md](../shared/go/library-language.md)
[shared/go/library-state.md](../shared/go/library-state.md)
[shared/go/transactions.md](../shared/go/transactions.md)
[shared/go/library-errors.md](../shared/go/library-errors.md)
[shared/go/sql-construction.md](../shared/go/sql-construction.md)
- Database: SQL with parameters only (`$1`), table and column names are constants; tables are named
  `<library>_<name>` so they never collide with a service's. Migrations follow `docs/migrations.md` of the service
  template; a released migration never changes (`docs/releasing.md`, «Миграции»).
  Choose integer widths by domain range; Squawk's `prefer-bigint-over-int` is excluded repository-wide (FIN-214).
[shared/go/library-time.md](../shared/go/library-time.md)

## Tests

[shared/tests/library-scope.md](../shared/tests/library-scope.md)
[shared/tests/library-usage.md](../shared/tests/library-usage.md)

Also:

[shared/tests/library-bug-fixes.md](../shared/tests/library-bug-fixes.md)
[shared/tests/idempotency-and-tombstone.md](../shared/tests/idempotency-and-tombstone.md)

## Checks

[shared/checks/api-snapshot.md](../shared/checks/api-snapshot.md)

[shared/checks/idempotency-and-tombstone.md](../shared/checks/idempotency-and-tombstone.md)

[shared/checks/checkout.md](../shared/checks/checkout.md)

[shared/checks/independent-statements.md](../shared/checks/independent-statements.md)


## Workflow

[shared/workflow/library-branches.md](../shared/workflow/library-branches.md)
- After the PR is open and all planned changes are pushed, request a review with one PR comment in Russian addressed
  to both reviewers; it starts with `@codex @claude`:

[shared/workflow/library-request.md](../shared/workflow/library-request.md)

[shared/workflow/review-integrations.md](../shared/workflow/review-integrations.md)
<!-- local-only -->
[shared/workflow/idempotency-and-tombstone.md](../shared/workflow/idempotency-and-tombstone.md)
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

[shared/review/library-readers.md](../shared/review/library-readers.md)

### General

- Write all review comments in Russian (summary and inline). Identifiers and quotes stay as they are.
[shared/review/library-findings.md](../shared/review/library-findings.md)
[shared/review/library-checklist.md](../shared/review/library-checklist.md)

### Security

[shared/review/library-security.md](../shared/review/library-security.md)
- New dependencies: flag a new library that gets network, storage or data access, so the owner decides on it.

### Tests

[shared/review/library-tests.md](../shared/review/library-tests.md)

### Compatibility

[shared/review/library-compatibility.md](../shared/review/library-compatibility.md)

### Checklist

- New code has unit tests; new functionality has integration tests; entry points have usage tests and examples.
- Every PR has a `CHANGELOG.md` line, except bot-only Renovate dependency PRs (summarised by the release PR);
  incompatible — under «Несовместимо», and the PR says so.
- A new client-facing error goes through `finerr`; a new reason or metadata key exists in `contracts` first.
- A new query by a key is scoped by its owner and has a test with another owner's key.
- A write that goes with an effect uses the service's transaction and fails without one.
- A new migration follows the service template's `docs/migrations.md`, passes squawk and up → down → up, and no
  existing file changed.
- A new metric is `finassist_<library>_…` with bounded labels and is listed in the README.
- No logger, registry, clock or setting is taken from process-wide state.
- Each suite independently meets total80; remaining uncovered scenarios and any deficit are explained in the PR.

## Renovate automation

[shared/renovate/automation.md](../shared/renovate/automation.md)

## Shared Go CI (FIN-372)

[shared/ci/private-inputs.md](../shared/ci/private-inputs.md)

[shared/ci/lint.md](../shared/ci/lint.md)

## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)
