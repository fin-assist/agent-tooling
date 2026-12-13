# Instructions for code agents

`github.com/fin-assist/go-grpc` (FIN-250) contains shared gRPC server, outgoing clients and request context.
Extracted from go-service-template; user/assistant business handlers, wire, access policy and jobs remain in services.
The library does not own identity keys, tombstone storage, migrations or service configuration.
Read README.md and this file before changes.

## Keep this file current

[shared/documentation/libraries.md](../shared/documentation/libraries.md)

## Where things are decided

[shared/decisions/library-contracts.md](../shared/decisions/library-contracts.md)

## Repository map

| What | Where |
|---|---|
| Package documentation: what the library does, what it needs from the service | `doc.go` |
| Public API of the library | `server/`, `client/`, `reqctx/`, `rpcmetric/` |
| Implementation details | `internal/` |
| No library migrations | services retain their own SQL; `internal/pgtest/` is test infrastructure only |
| PostgreSQL for tests, up → down → up check | `internal/pgtest/`: only server selection; databases, file rules and the walk delegate to the tagged `go-migrate` (`migratetest`, `migrate.Validate`; FIN-321) |
| Integration guide for services | `README.md`, «Внедрение» |
| Versions, compatibility, releases, Renovate | `docs/releasing.md`, `CHANGELOG.md`, `.github/workflows/release.yml`, `renovate.json` |
| Independent statements coverage guards and changelog checks | `scripts/` |
| CI, lint | `.github/workflows/ci.yml`, `.github/workflows/private-ci-inputs.yml`, `.finassist-ci.json` (shared source and overrides), `Makefile` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

Versions are in `go.mod` (Go toolchain included), the pinned shared source `common/versions.json` (linters)
and `Makefile` (local gorelease, required to match the pinned `shared-api.yml` in CI), `internal/pgtest.DefaultImage` (PostgreSQL), `go-migrate` (test-only, FIN-321). The same pieces as the services where needed: pgx v5,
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

## FIN-250 extraction compatibility

Keep server metrics `grpc_server_handled_total`, `grpc_server_handling_seconds`, `finassist_grpc_denied_total`
and client metrics `grpc_client_handled_total`, `grpc_client_handling_seconds`: their existing names are compatibility
contracts, an explicit exception to the generic metric prefix convention. Policy is supplied by the service.
`Rule.AllowDeleted` preserves user cleanup semantics: default false, evaluated only after caller and token checks.
Only exact ModelUser methods may enable it; Check/Serve reject wildcard or other models. Metadata cannot enable it. Identity verifiers and tombstones
remain consumer interfaces, not reimplementations of go-identity/go-tombstone. Dev verifiers/tokens and reflection
must only be wired in development by the service. The library never reads ENV/AUTH_MODE.
The root package has documentation only; ordinary production code in all subpackages shares the same coverage denominator.

FIN-620: count logical unary and streaming RPCs once at completion. The service supplies any stream
payload classifier and fixed contract codes. Preserve native gRPC status (including DeadlineExceeded),
registry reason precedence, and the label schema and bucket compatibility described in README.md.

FIN-250 security correction: never log raw handler, verifier, tombstone or validation errors,
panic values or stack traces. Record only safe event/method/code/reason; keep status/details,
RED and recovery semantics. Tests assert absence of sensitive causes in unary and streaming logs.

FIN-260: controller admission requires exact case-sensitive lowercase true. The independent gate
has no secrets, Environment or checkout. Disabled CLI returns before token/config/event/API;
--bootstrap is explicit and credential-required independently of activation. Preserve enabled
identity/protection/current-head guards. No runtime/coverage weakening, controller activation,
branch protection or bootstrap mutation is authorized by the code change itself.

## Shared Go CI (FIN-372)

[shared/ci/private-inputs.md](../shared/ci/private-inputs.md)

[shared/ci/lint.md](../shared/ci/lint.md)


## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)
