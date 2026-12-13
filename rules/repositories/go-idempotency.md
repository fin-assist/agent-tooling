# Instructions for code agents

The `idempotency` Go library of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank,
operations, analytics, LLM assistant), FIN-78, made from `fin-assist/go-library-template`. The Go services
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
| Public API of the library | `types.go`, `context.go` (unary/stream metadata, hashes incl. HashUpload, completion), `engine.go` (Do/Reserve/DoReserved/Release), `storage.go` (Cleanup), `codec.go` (stored outcomes) |
| Implementation details | `internal/` |
| Migration source for the service runner (`Migrations`, `MigrationsName`, `MigrationsTable`) | `migrations.go`, `migrations/` |
| PostgreSQL for tests, up → down → up check | `internal/pgtest/`: only server selection; databases, file rules and the walk delegate to the tagged `go-migrate` (`migratetest`, `migrate.Validate`; FIN-317) |
| Integration guide for services | `README.md`, «Внедрение» |
| Public consumer composition with published Manager, outbox and tombstone (FIN-244) | `fin244_manager_test.go`, `fin244_manager_example_test.go`; no concrete manager in production interfaces |
| Versions, compatibility, releases, Renovate | `docs/releasing.md`, `CHANGELOG.md`, `.github/workflows/release.yml`, `renovate.json` |
| Native statements coverage, suite guards, changelog checks | `scripts/` |
| CI, lint | `.github/workflows/ci.yml`, `.github/workflows/private-ci-inputs.yml`, `.finassist-ci.json` (shared source and overrides), `Makefile` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

Versions are in `go.mod` (Go toolchain included), the pinned shared source `common/versions.json` (linters)
and `Makefile` / pinned `shared-api.yml` (matching gorelease pins), `internal/pgtest.DefaultImage` (PostgreSQL), `go-migrate` (test-only, FIN-317). The same pieces as the services where needed: pgx v5,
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
- Database: value/state validation belongs in Go, not CHECK/EXCLUDE, triggers or stored functions; docs/schema.md maps each invariant to its code and tests. SQL with parameters only (`$1`), table and column names are constants; tables are named
  `<library>_<name>` so they never collide with a service's. Migrations follow `docs/migrations.md` of the service
  template; a released migration never changes (`docs/releasing.md`, «Миграции»).
[shared/go/library-time.md](../shared/go/library-time.md)

## Idempotency integration

- Core Request.Endpoint is a stable operation ID (1-256 bytes), independent of transport. The gRPC adapter supplies a full method; HTTP callers use a static operation name or method/route template and construct Request explicitly. Response.Body is opaque service-serialized data; http_usage_test.go covers JSON over a real HTTP handler.

- The service starts every primary READ COMMITTED transaction. `WithCompletion` wraps the entire effect transaction and commit; Do/DoReserved observe both original request cancellation and the completion deadline until the callback starts.
- Return the Do error from the transaction callback; `Result.Err` is a validated contract error returned to gRPC only after commit. `ErrNotStored` requires rollback and preserves the domain error in Result.Err.
- AskQuestion: commit Reserve, check consent outside the transaction, then DoReserved; rollback and Release in a new bounded transaction on failure. Reservation TTL is 15 seconds, checked again at completion.
- FIN-229: ReleaseIfCurrent returns whether the caller removed its own unfinished, unexpired reservation. Only true authorizes service compensation in that same primary transaction; rollback restores both. False, including a zero token, authorizes no compensation. Check expiry after the row lock. Existing Release remains housekeeping, with no ownership signal.
- FIN-226: Response.OwnerID optionally binds a result to the account discovered by the effect without changing scope. It is stored atomically, returned on fresh/replayed results and checked against the payload. A no-user auth replay must reject a missing owner and run the service tombstone guard before returning secrets. Purge matches scope OR owner_id; never purge the whole nil scope.
- FIN-230: Response.Resource optionally binds a saved outcome to an internal Type/ID; BindResource attaches it to the caller's live fenced reservation before external work, atomically with the resource claim. DoReserved inherits the binding and rejects replacement. Metadata is compared to the payload on replay; no scope/owner/TTL or authorization semantics change. Apply migrations004/005 before the new code. The service owns resource/user guards, NOWAIT locks and scoped purge SQL; a key query cannot protect against uncommitted/new bindings without the service guard. No business workflow, PII or resource FK in this library.
- RefreshTokens requires encrypted 60-second storage; Register and StartPhoneVerification also require encryption of their token-bearing responses. Only the busy-phone-number outcome of StartPhoneVerification opts into saved RATE_LIMITED with DuplicateRetryAt.
- FIN-297: StreamInterceptor applies the unary key rules once when a stream opens; FromContext works on stream.Context(). UploadStatement hashes HashUpload(HashFile(chunks), file_name) = SHA-256(SHA-256(content) ‖ file_name) exactly as contracts grpc-api.md section 6; the handler calls Do after the last chunk; FILE_TOO_LARGE precedes Do and is not stored. upload_usage_test.go/upload_api_test.go use the generated client-streaming client on bufconn with PostgreSQL.
- FIN-225: codec preserves validated structured Status/unknown Any. Busy replay refreshes only RetryInfo from stored absolute RetryAt and injected Clock, revalidating the method/reason/metadata/Response binding. Optional waits have an additive private RetryInfoUntil payload anchor; unanchored legacy waits are removed rather than restarted, and known elapsed waits are fulfilled and removed. RequestRetryInfo stays service-owned: absence/false never upgrade; replay true is capped when its advertised ceil-second instant is not strictly before actual row expiry or timing is unknown. Busy expiry remains RetryAt, so cached busy outcomes cannot grant positive replay advice. No row TTL/SQL/public API change or global first-use proof. The owner must publish the new library tag before a dependent service PR uses this behavior.
- README contains wiring, replay-time expires_in handling, cleanup, purge and endpoint checklist; usage_test.go exercises a generated client against real gRPC/PostgreSQL.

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
- FIN-227: historical releases through v0.4.0 were tagged before their CHANGELOG sections. Recovery is a separate
  release PR, not a moved tag or a rerun of the old workflow: it reads CHANGELOG from the immutable tag commit.
  Follow `docs/releasing.md` for the v0.4.1 recovery and distinguish a published module/GitHub Release from a
  successful Release workflow.
- Release publication is repeatable: `scripts/publish-release.py` reconciles the title/notes of an existing
  stable release. A manual `Release` run from main accepts an existing tag, validates its own CHANGELOG and
  main ancestry, and uses the publisher from main. It never creates or changes tags; see docs/releasing.md.
  `scripts/validate-release.sh` is saved from main too; `test_validate_release.py` verifies actual tag ancestry
  in temporary Git repositories, including a side-branch tag when dispatch GITHUB_SHA points to main.
- After the PR is open and all planned changes are pushed, request a review with one PR comment in Russian addressed
  to both reviewers; it starts with `@codex @claude`:

[shared/workflow/library-request.md](../shared/workflow/library-request.md)

[shared/workflow/review-integrations.md](../shared/workflow/review-integrations.md)
<!-- local-only -->
[shared/workflow/idempotency-and-tombstone.md](../shared/workflow/idempotency-and-tombstone.md)
- Waiting for the review: react to the PR's GitHub events when the session receives them; otherwise check 3 minutes
  after the request, then every 2 minutes. A reviewer has answered when it posted its review or summary for the
  latest commit; for Codex (`chatgpt-codex-connector[bot]`) «Didn't find any major issues» or a 👍 without a comment
  also counts only for the current commit/latest request. If Codex has no result after 5 minutes, request it again
  on the current SHA and repeat every 5 minutes until a result, explicit integration error or owner stop. Running
  and the eyes reaction do not count; no 15-minute cutoff applies to Codex. Other reviewers have a 15-minute cutoff.
  Follow the owner's current choice of reviewers. The cycle ends when requested reviewers answered and no thread is open.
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
