# Instructions for code agents

The `identity` Go library of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank,
operations, analytics, LLM assistant), FIN-119, made from `fin-assist/go-library-template`. The Go services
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
| Public API of the library | root package: `verify.go`, `keys.go`, `providers.go`, `tokens.go`, `context.go`, `grpc.go`, `http.go`, `metrics.go`, `assembly.go` (service assembly, FIN-273) |
| Implementation details | `internal/` |
| Integration guide for services | `README.md`, «Внедрение» |
| Versions, compatibility, releases, Renovate | `docs/releasing.md`, `CHANGELOG.md`, `.github/workflows/release.yml`, `renovate.json` |
| Suite execution/profile guards and native coverage policy, changelog checks | `scripts/` |
| CI, lint | `.github/workflows/ci.yml`, `.github/workflows/private-ci-inputs.yml`, `.finassist-ci.json` (shared source and overrides), `Makefile` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

Versions are in `go.mod` (Go toolchain included), the pinned shared source `common/versions.json` (linters)
and `Makefile` / pinned `shared-api.yml` (matching gorelease pins), `internal/pgtest.DefaultImage` (PostgreSQL). The same pieces as the services where needed: pgx v5,
golang-migrate, grpc-go, protobuf, prometheus client_golang, testcontainers-go, squawk. A new dependency is named in
the PR with why it is needed: every service that imports the library inherits it.

## Identity implementation

- `KeyCache` takes a `JWKSProvider`; `UserKeys` uses the generated user client, `HTTPKeys` pins an HTTPS Kubernetes endpoint. Refresh is serialized, bounded and limited even on failure; the shared 5-second fetch survives cancellation of its triggering request. Run checks every 30 seconds and refreshes at half the maximum snapshot age (minimum age 2 minutes); the network rate limit stays one minute, normally giving retries in 60-90 seconds before scheduler/gate delays. HTTPKeys can use a separate rotating API-server-audience TokenSource.
- User access tokens: Ed25519 / ES256, required exp/iss/aud/sub; iat/nbf allow 5 seconds of skew while exp stays strict; errors use `finerr.InvalidToken` (including expired access tokens). No fresh key snapshot is not a verdict: verifiers, `Server` and `HTTP` return a bare `UNAVAILABLE` (bare `CANCELED`/`DEADLINE_EXCEEDED` for an ended request context), never `INVALID_TOKEN`, so a key outage does not log users out (FIN-293); an unknown kid in a fresh snapshot stays invalid (`unknown_key`). Kubernetes additionally binds namespace, serviceaccount name and sub. Stage keys bind kid=sub to one service, and both stage constructors reject prod/unknown environments.
- `Server` copies an exact method/caller/model table. `UserID` is only a verified sub; `SystemUserID` accepts a request field only after System admission. Streams check identity on admission and user_id on each RecvMsg. Client interceptors forward only a package-verified access token.
- JWKS parsing (FIN-311) skips a JWK of unsupported type or purpose (unknown kty/crv/alg, use other than sig, key_ops without verify, RSA over 4096 bits) and rejects the whole set for broken data (JSON, limits, missing kty, missing or duplicate kid across all keys including skipped ones, bad material of a supported type, weak RSA, nothing supported). A skipped kid is an unknown kid. `NewObservedKeyCache` reports skipped keys per snapshot to the `finassist_identity_jwks_skipped_keys` gauge.
- `NewAssembly` (FIN-273) is the one constructor services call: Env `prod` builds Kubernetes service identity (CA-pinned HTTPS JWKS with a separate API token, projected outgoing token), `stage` builds file-key stage identity; every other Env, including `dev`, is refused, and stage key files are refused in prod. User keys come from `DialUser` (a service-owned go-grpc connection carrying the assembly's tokens) or, in the user service, a local `UserKeys` provider. It reads only configured files, never the environment; a failed construction leaves nothing registered or open. `Run` drives every key cache and `Close` releases the connection and transport. `UserKeysReady` reports whether the current user JWKS has a fresh access-token key, using the same cache without network I/O. `ServiceKeysReady` uses the current Kubernetes JWKS in prod and the synchronously validated file keys in stage. The usage tests wire the assembly into the go-grpc server/client chain (go-grpc is a test-only dependency).
- Integration/usage tests use TLS httptest, actual files and generated gRPC clients on bufconn; this library has no database or migrations and requires no PostgreSQL.
- Services migrating from the template must adapt its context accessors/tombstone chain; the library context is distinct. See README bootstrap and wiring.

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
[shared/go/identity-and-worker.md](../shared/go/identity-and-worker.md)
[shared/go/transactions.md](../shared/go/transactions.md)
[shared/go/library-errors.md](../shared/go/library-errors.md)
[shared/go/sql-construction.md](../shared/go/sql-construction.md)
[shared/go/library-database.md](../shared/go/library-database.md)
[shared/go/library-time.md](../shared/go/library-time.md)

## Tests

[shared/tests/library-scope.md](../shared/tests/library-scope.md)
[shared/tests/library-usage.md](../shared/tests/library-usage.md)

Also:

[shared/tests/library-bug-fixes.md](../shared/tests/library-bug-fixes.md)
[shared/tests/identity-and-outbox.md](../shared/tests/identity-and-outbox.md)

## Checks

[shared/checks/api-snapshot.md](../shared/checks/api-snapshot.md)

[shared/checks/identity-and-outbox.md](../shared/checks/identity-and-outbox.md)

[shared/checks/checkout.md](../shared/checks/checkout.md)

[shared/checks/coverage-reports.md](../shared/checks/coverage-reports.md)

## Workflow

[shared/workflow/library-branches.md](../shared/workflow/library-branches.md)
- After the PR is open and all planned changes are pushed, request a review with one PR comment in Russian addressed
  to both reviewers; it starts with `@codex @claude`:

[shared/workflow/library-request.md](../shared/workflow/library-request.md)

[shared/workflow/review-integrations.md](../shared/workflow/review-integrations.md)
<!-- local-only -->
[shared/workflow/identity-and-outbox.md](../shared/workflow/identity-and-outbox.md)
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
- A new migration follows the service template's `docs/migrations.md`, passes squawk and up → down → up, and no
  existing file changed.
- A new metric is `finassist_<library>_…` with bounded labels and is listed in the README.
- No logger, registry, clock or setting is taken from process-wide state.
- Each suite independently meets total80; any deficit is reported explicitly with reachable scenario gaps.

## Renovate automation

[shared/renovate/automation.md](../shared/renovate/automation.md)

## Shared Go CI (FIN-372)

[shared/ci/private-inputs.md](../shared/ci/private-inputs.md)

[shared/ci/lint.md](../shared/ci/lint.md)

## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)
