# Instructions for code agents

`fin-assist/go-migrate` (FIN-251 / FIN-248) is the shared PostgreSQL migration runner,
extracted from the service template. The root `migrate` package owns dedicated migration
connections, ordered sources and separate version tables. Public `migratetest` accepts an
explicit admin DSN / caller-owned empty database; it never reads environment or starts
containers. Services adopt the tagged library in their own PRs. Read `README.md` first.

## Keep this file current

[shared/documentation/libraries.md](../shared/documentation/libraries.md)

## Where things are decided

[shared/decisions/library-contracts.md](../shared/decisions/library-contracts.md)

## Repository map

| What | Where |
|---|---|
| Package documentation: what the library does, what it needs from the service | `doc.go` |
| Public API of the library | root package (`*.go`); subpackages only for parts with different consumers |
| Implementation details | `internal/` |
| Ordered source runner, queue/timeouts and operations | `migrate.go` |
| Error-returning up/down/up check | `check.go` |
| Safe operator error text with typed diagnostics | `internal/safeerror/` (included in every denominator) |
| Public consumer testing helpers | `migratetest/` (included in all coverage denominators) |
| SQL fixtures only; no runtime migration metadata or dummy migrations | `testdata/` |
| Repository-only PostgreSQL test support | `internal/pgtest/` (the sole exact coverage exclusion) |
| Integration guide for services | `README.md`, «Внедрение» |
| Versions, compatibility, releases, Renovate | `docs/releasing.md`, `CHANGELOG.md`, `.github/workflows/release.yml`, `renovate.json` |
| Independent statements coverage guards and changelog checks | `scripts/` |
| CI, lint | `.github/workflows/ci.yml`, `.github/workflows/private-ci-inputs.yml`, `.finassist-ci.json` (shared source and overrides), `Makefile` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

Versions are in `go.mod` (Go toolchain included), the pinned shared source `common/versions.json` (linters)
and `Makefile` (local gorelease, required to match the pinned `shared-api.yml` in CI), `internal/pgtest.DefaultImage` (PostgreSQL). The same pieces as the services where needed: pgx v5,
golang-migrate, grpc-go, protobuf, prometheus client_golang, testcontainers-go, squawk. A new dependency is named in
the PR with why it is needed: every service that imports the library inherits it.

[shared/build/go-toolchain.md](../shared/build/go-toolchain.md)
[shared/build/docker.md](../shared/build/docker.md)
- `make lint` and `make api` run the pinned tools through `go run`; no separate install.
[shared/build/script-checks.md](../shared/build/script-checks.md)
[shared/build/python-dependencies.md](../shared/build/python-dependencies.md)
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
- **Migration runner exception:** this library opens and closes its own dedicated queue/engine connections;
  it never uses an application transaction. The caller supplies primary DSN, context, timeouts and logger.
  `DefaultConfig` uses discard logging; nil logger is safe. Cancellation is checked between native
  per-file Steps under the continuously held queue lock; never use upstream GracefulStop (v4.20.1 race).
  Preserve Down ErrShortLimit.Short and genuine SQL errors when cancellation races with a failure.
  Wrap native diagnostics in safe stage-only Error text; never forward native Printf logs.
  ErrInvalidDSN never retains the unsafe parser cause. Other causes remain accessible through
  errors.Is/As for programmatic handling only; never log/expose unwrapped diagnostics.
  Public harness owns only databases created by
  `migratetest.DSN`; `CheckUpDownUp` never creates/drops the caller-supplied database.
[shared/go/transactions.md](../shared/go/transactions.md)
[shared/go/library-errors.md](../shared/go/library-errors.md)
[shared/go/library-database.md](../shared/go/library-database.md)
[shared/go/sql-construction.md](../shared/go/sql-construction.md)
[shared/go/validation.md](../shared/go/validation.md)
[shared/go/library-time.md](../shared/go/library-time.md)

## Tests

[shared/tests/library-scope.md](../shared/tests/library-scope.md)
[shared/tests/library-usage.md](../shared/tests/library-usage.md)

Also:

[shared/tests/library-bug-fixes.md](../shared/tests/library-bug-fixes.md)
- FIN-243 requires independent unit/integration/public API total80 statements gates; see Independent coverage below.
  Coverage percentages do not replace scenario review.

## Checks

[shared/checks/api-snapshot.md](../shared/checks/api-snapshot.md)

[shared/checks/library-ci.md](../shared/checks/library-ci.md)

[shared/checks/checkout.md](../shared/checks/checkout.md)

[shared/checks/independent-coverage.md](../shared/checks/independent-coverage.md)

[shared/checks/library-collection.md](../shared/checks/library-collection.md)

## Workflow

FIN-260: unless RENOVATE_POLICY_ENABLED is exactly case-sensitive `true`, controller CLI exits
before credentials, config/event reads or API calls. An independent permissionless shell gate
has no secrets, checkout or Environment and emits only literal true/false before privileged
job admission; never compare the raw variable with case-insensitive Actions equality.
Explicit --bootstrap always requires RENOVATE_POLICY_TOKEN and remains independent of activation.
Preserve all enabled identity/protection/CI guards. FIN-447 additionally requires exactly one GitHub Actions
App15368 binding for every configured required context and explicit no-force/no-delete target protection.
Conflicting or unknown PR mergeability blocks retry claims, quarantine and close at entry and final freshness
checks; known nonconflicting blocked red CI may still receive its one retry. Bootstrap both own presets and prove resolver
success before merging own-ref config; actual protections, credentials and activation are owner operations.

[shared/workflow/library-branches.md](../shared/workflow/library-branches.md)
- After the PR is open and all planned changes are pushed, request a review with one PR comment in Russian addressed
  to both reviewers; it starts with `@codex @claude`:

[shared/workflow/library-request.md](../shared/workflow/library-request.md)

[shared/workflow/review-integrations.md](../shared/workflow/review-integrations.md)
<!-- local-only -->
[shared/workflow/library-review.md](../shared/workflow/library-review.md)
[shared/workflow/waiting.md](../shared/workflow/waiting.md)
- Address findings in follow-up commits on the same branch, reply in the thread and resolve it, then request a
  review again. Agents never merge a PR; the owner does.

## Code Review Rules

[shared/review/skill-selection.md](../shared/review/skill-selection.md)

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
[shared/review/library-migrations.md](../shared/review/library-migrations.md)
- A new metric is `finassist_<library>_…` with bounded labels and is listed in the README.
- No logger, registry, clock or setting is taken from process-wide state.
- Each suite independently meets its total80 statements gate; unmet scenarios and coverage remain explicit.

## Renovate automation

[shared/renovate/automation.md](../shared/renovate/automation.md)

## Shared Go CI (FIN-372)

[shared/ci/private-inputs.md](../shared/ci/private-inputs.md)

[shared/ci/lint.md](../shared/ci/lint.md)


## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)
