# Instructions for code agents

The `user` service of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank, operations,
analytics, LLM assistant): phone sign-in confirmed by a callback call, registration, access and refresh tokens,
profile, consents and their documents, account deletion, JWT signing keys for the other services; it starts
`PurgeUserData` and `SetUserTimezone` in other services through the outbox. Contract: `finassist.user.v1` in
`fin-assist/contracts` (`docs/api.md` 1–2, `docs/grpc-api.md` 7.1). Made from `fin-assist/go-service-template`
(`main` 740a202, FIN-191). Read by Claude Code (through `CLAUDE.md`) and by Codex. This file is the orientation map:
read it and `README.md` first, then open only what the task touches.

## Keep this file current

[shared/documentation/services.md](../shared/documentation/services.md)

## Where things are decided

[shared/decisions/service-contracts.md](../shared/decisions/service-contracts.md)
- Shared code: Go libraries made from `fin-assist/go-library-template` (FIN-118) — `go-identity`, `go-idempotency`,
  `go-outbox`, `go-tombstone`, `go-postgres` (v0.7.0), `go-grpc` (v0.3.0), `go-http-outcome` (v0.3.0), `go-worker` (v0.1.0, FIN-252), `go-migrate` (v0.2.0, FIN-251/262). The service imports them at tagged versions and wires them in `internal/app` by the
  «Внедрение» section of their README; versions and compatibility — `docs/releasing.md` of the library template.
  Code that more than one service needs goes into a library (its own FIN issue), not into a copy here.
[shared/decisions/architecture.md](../shared/decisions/architecture.md)

User uses go-grpc v0.3.0 server/client/reqctx, go-migrate v0.2.0 and go-worker v0.1.0 directly; no local transport/context/runner copies. go-postgres v0.7.0 owns pool lifecycle; routing and business transaction mapping remain service-owned. Workers receive the logger, SystemClock and explicit five-second restart delay. Shared tests belong to the libraries; service identity, ACL, SQL and RPC scenarios remain here.
When `BACKGROUND_JOBS_POD_LABELS_FILE` is configured, the runtime starts jobs that
process shared application state only under the stable Rollout label. Identity refresh
and the per-pod Watch listener run on both revisions. See the rollout configuration in `docs/config.md`.

FIN-364 uses contracts/gen/go v0.7.0. Usecase-owned `domain.WithRequestRetry` marks only explicit refusal phases; `adapter/grpc/retryinfo` serializes that decision after mapping, and `adapter/idempotency.StartEngine` preserves callback advice before encoding. Never infer permission from a reason/status or decorate an old decoded cache. Positive advice also permits strictly read-only unknown recovery before its captured deadline. Terminal original dispatched duplicate/unknown keys carry false; storage/COMMIT failures do not inherit callback advice. See `docs/errors.md` and FIN-364 below.

## Current implementation (FIN-219)

Functional RPCs: GetConsentDocument, GetSigningKeys, GetAssistantConsentStatus, GetProfile,
UpdateProfile, GrantAssistantConsent, RevokeAssistantConsent, Register, RefreshTokens,
Logout, DeleteAccount, WatchPhoneVerification, StartPhoneVerification, GetReviewLoginAvailability and
ReviewLogin (15 baseline RPCs). The last two are the removable FIN-656 RuStore path. The four PasskeyService RPCs
require migrations 000009–000013 and a verified Android RP configuration. See docs/passkeys.md. Configuration and the
manual release sequence are in `docs/config.md`.
The default executable disables phone creation. FIN-139/216 adds opt-in Zvonok V1,
a transactional uniform number selector, a separate checked postback listener and
a Watch fallback. FIN-147 permits opt-in Zvonok in prod. FIN-81 tracks the global budget controls.
FIN-122 adds PHONE_PROVIDER=fake in dev/stage, restricted to synthetic +7000000xxxx.
Creation completion, shared selector, common Confirm and replay commit atomically;
fake recovery is stateless. Prod startup forbids fake; common Confirm rejects the
synthetic namespace for every provider and emits a private-label-free counter/ERROR.
The alert rule is prepared in deploy/prometheus; deployment activates it separately.
Balance monitoring is deferred to FIN-233 and does not block FIN-139/216.
Real campaign acceptance still awaits external evidence.
Do not claim production phone sign-in is ready. go-identity v0.4.0 `NewAssembly` (FIN-325)
supplies the verifiers, outgoing token and one `identity-keys` refresh job: ENV=prod is Kubernetes,
ENV=stage file keys, verify in dev is refused; standard AUTH_* variables, renamed old names fail
startup. Keep the existing server ACL and reqctx chain, without a second identity interceptor.
The signing package supplies its local JWKS provider as `UserKeys` (no self-RPC); incoming user
tokens use JWT_ISSUER/JWT_AUDIENCE. go-tombstone
v0.1.0 reads primary and its migration source precedes the service. Assistant documents check
the conditional user token and tombstone in their handler; personal-data documents are public
to authenticated bank-bff. Signing key files are required even in insecure-dev. Make up/run
create an ignored .local key through `cmd/dev-key` (not shipped in the service image); never put that directory in git or the Docker build context.

Profile writes take the tombstone guard and the user row lock in one primary transaction.
Assistant consent is effective only for the current document version; Status is primary-only,
assistant-only SYSTEM per grpc-api.md 3.3, despite the mixed-model comment in the proto.
go-outbox v0.2.0 publishes timezone changes through `NewPublisher(a.DB, a.clock())` in the
caller-owned transaction; Publish requires its callback context and does not commit.
The dispatcher runs as `worker.Job{Name: "outbox", Run: dispatcher.Run}` with a service
lifecycle context, never a go-postgres transaction context (`postgres.ErrForeignTransaction`).
Its internal Manager uses a pinned connection from a dedicated primary pool; selection
commits before RPC, and the session advisory lock survives through acknowledgement.
Delivery uses operator-configured recipients and system credentials only.
Timezone defaults to bank-statement-data and assistant; deletion requires bank-statement-data,
analytics and assistant. Pool capacity is at least the union of recipients + 3. Missing configured peer addresses fail startup. See docs/profile.md.

Start, Register and RefreshTokens use go-idempotency v0.6.0 with encrypted no-user replies
and result ownership (FIN-226). Start also binds reservations and cached replies,
including busy refusals, to the verification request through Resource (FIN-230).
Their key/effect transactions use a dedicated primary pool; IP attempts commit in
the ordinary pool before token checks, even for rejected secrets. Reuse rolls the
non-cacheable 401 back, then rechecks and commits revocation before returning it.
Response.OwnerID binds cached secrets to the actual account in idempotency_keys:
replay requires an owner and takes its tombstone guard; deletion purges scope OR owner_id.
Two distinct confirmed registration tokens for one phone create separate sessions
without overwriting an existing account (owner decision, FIN-219). Logout has its own
exact ModelUser rule (grpc-api.md 3.3) and deletes only the token owner's chain (FIN-285).
See docs/auth.md.

DeleteAccount uses the exact ModelUser AllowDeleted rule so a verified old access token
can repeat deletion; other calls still reject tombstoned identities. Purge atomically removes
local data, owned/scoped cached credentials, every request of the phone and old timezone
jobs, then schedules user.deleted. Repeats add no jobs. Cached-key locks use NOWAIT:
a busy replay rolls back the whole deletion before retrying, bounded by the caller and
10 seconds. Never wait for an auth key while retaining the tombstone guard. See docs/deletion.md.

Start commits the library reservation, four rate-limit slots and phone claim before
calling Provider.Create/Recover outside a transaction. Its durable phone_verification.start_*
fields own recovery and refundable windows. Library Resource binds the own reservation
and successful/busy caches to the request ID; busy keys never overwrite attempt fields. Completion takes key -> guard/user -> request;
fresh claims take key -> limits -> guard/user -> request -> BindResource. Selector runs inside
the completion transaction. Only ReleaseIfCurrent permits refund after a definite provider
rejection, in the same transaction as release; uncertain outcomes keep their claim only until the captured unknown deadline. Receipt and terminal key evidence survive independently.
Deletion also purges successful and busy Start caches through phone links, including
keys created before the account existed. Cleanup retains requests while a Resource cache is live. Purge locks request parents
before its NOWAIT key snapshot; busy claims take KEY SHARE to close the uncommitted-link race.
Runtime backend selection is PHONE_PROVIDER; app.WithPhoneBackend and WithZvonokTransport
are trusted assembly seams for API tests. The endpoint stays pinned to HTTPS Zvonok V1.

Phone confirmation accepts provider-checked Proof through the trusted Go usecase only.
The Zvonok ingress handler accepts only the fixed provider IP (forwarding headers only
from configured trusted proxies), resolves a local call ID, then checks its status/phone
with the provider API. Postback phone/status hints never constitute proof. Watch commits an IP attempt before secret lookup. A shared
primary LISTEN connection serves bounded pending subscriptions; subscribe then re-read closes
the snapshot/notification gap. Ciphertext uses a separate AES-256 key and binds request ID
plus verification-token hash. Existing-user confirmation takes Guard -> user -> request;
result reads retry if ownership changes before the shared request lock. No stream retains
its transaction. Results live 15 minutes from confirmation, independent of request expiry.
Cleanup commits request-only wiping/release, session-only detachment and unreferenced old
request deletion separately: never retain both session/request row locks in reverse order.
See docs/verification.md, including capacity/availability metrics and key retention.

## Repository map

| What | Where |
|---|---|
| Commands `serve`, `migrate`: listeners, shutdown | `cmd/user/` (`serve.go`, `migrate.go`) |
| Assembly: identity, pools, server; wiring of adapters, usecases and handlers (`wire()`), the access table (`AccessPolicy()`), migration sources | `internal/app/` (`app.go`, `wire.go`) |
| The whole service in-process for API tests | `internal/app/apitest/` |
| Access JWT signing, rotation snapshot, local public JWKS | `internal/signing/` |
| Opening secret files with the owner-only check (systemd credentials 0400/0440) | `internal/secretfile/` |
| Opaque 256-bit secrets, shared IANA timezone validation | `internal/token/`, `internal/domain/` |
| Registration, refresh rotation/reuse and logout | `internal/auth/`, `internal/adapter/grpc/auth/`, `internal/adapter/postgres/auth.go` |
| Phone creation/recovery, confirmation, snapshots, Watch and notification fanout | `internal/verification/`, `internal/adapter/verificationcrypto/`, `internal/adapter/postgres/verification*.go`, `internal/app/phone.go`, `internal/app/sessions.go` |
| Current consent-document usecase | `internal/consent/` |
| Profile settings, consent lifecycle and system status | `internal/profile/`, `internal/adapter/grpc/profile/`, `internal/adapter/postgres/profile.go` |
| Atomic deletion and local data purge | `internal/deletion/`, `internal/adapter/postgres/deletion.go` |
| Timezone/deletion events and dispatcher assembly | `internal/adapter/outbox/`, `internal/app/outbox.go` |
| Entities, invariants and cross-layer constants (values only; no pgx, gRPC or generated code) | `internal/domain/` |
| Usecases and the interfaces of repositories and clients they need | `internal/<feature>/` |
| gRPC server, interceptors, access table types, identity and tombstone interfaces | `github.com/fin-assist/go-grpc/server`; rules — `docs/server.md` |
| gRPC handlers (messages ↔ usecases) | `internal/adapter/grpc/<feature>/` |
| Pools, transaction manager, repositories | `internal/adapter/postgres/`; rules — `docs/migrations.md`, «Запросы на pgx» |
| Migration runner and the PostgreSQL for tests | `github.com/fin-assist/go-migrate`, public `go-migrate/migratetest`, local server selection `internal/testdb/` |
| SQL migrations (embedded) and the tests of their keys, cascades and expected queries | `migrations/`; rules — `docs/migrations.md`; the schema, its keys, expected queries and the invariants kept by code — `docs/schema.md` |
| Clients of other services, service token source | `github.com/fin-assist/go-grpc/client` |
| Zvonok V1 client and checked HTTP postback | `internal/adapter/zvonok/`, `internal/verification/check.go`, `docs/zvonok.md` |
| Runtime fake, synthetic namespace, production proof protection | `internal/adapter/fakephone/`, `internal/verification/test_phone.go`, `docs/fake-phone.md` |
| Public callback pool, transactional selection and rolling outcomes | `internal/verification/numbers.go`, `internal/adapter/postgres/verification_numbers.go` |
| Background jobs | `github.com/fin-assist/go-worker` |
| Configuration: every variable with its default and description | `internal/config/vars.go` (`Vars`); generated tables — `docs/config.md` |
| Request-scoped values (request ID, caller, user, bank-bff hints) | `github.com/fin-assist/go-grpc/reqctx` |
| Authentication limits, fixed windows and commit-aware metrics; integration rules | `internal/ratelimit/`, `internal/adapter/postgres/limits.go`, `docs/limits.md`; `apitest` pins the limiter clock (`app.WithLimitClock`, `Env.LimitNow`, FIN-313) so a scenario never straddles a window |
| Logger, metrics endpoint, readiness and service dashboard | `internal/logx/`, `internal/ops/`, `deploy/grafana/user.json`; metrics in `docs/server.md` |
| Image, local run, stand | `Dockerfile`, `compose.yaml`, `Makefile`, `deploy/systemd/` |
| CI, lint | `.github/workflows/ci.yml`, `.finassist-ci.json` (shared source and overrides) |
| Service versions, release notes and repeatable GitHub Release | `CHANGELOG.md`, `docs/releasing.md`, `.github/workflows/release.yml`, `scripts/changelog.py` |
| Dependency updates | `renovate.json` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

Versions are in `go.mod` (Go toolchain included), `.github/workflows/ci.yml` and `common/versions.json` in the pinned shared CI source (golangci-lint), `compose.yaml`
and `migratetest.DefaultImage` (PostgreSQL). Main pieces: grpc-go, protobuf, protovalidate, pgx v5, golang-migrate,
prometheus client_golang, testcontainers-go, squawk; the fin-assist libraries above. A new dependency is named in
the PR with why it is needed.

[shared/build/go-toolchain.md](../shared/build/go-toolchain.md)
[shared/build/docker.md](../shared/build/docker.md)
- `make lint` runs the pinned golangci-lint through `go run`; no separate install.
- Shared lint and script tests require Python 3.11+ with PyYAML; the pinned source cache must remain unmodified.
[shared/build/service-coverage.md](../shared/build/service-coverage.md)
- Every test or lint run gets a timeout (`timeout 600 make test` or the tool's own): a hung run blocks the session.
- A local `serve` for a smoke check: `ENV=dev AUTH_MODE=insecure-dev SERVICE_NAME=user DB_PRIMARY_DSN=… make run`;
  `/readyz` on `HTTP_ADDR` requires PostgreSQL and fresh Kubernetes keys in prod and drops to 503 at SIGTERM, before `SHUTDOWN_DELAY` (FIN-289).

## Principles

Priorities when they pull apart, in this order:

[shared/principles/priorities.md](../shared/principles/priorities.md)

[shared/principles/services.md](../shared/principles/services.md)

## Writing code

[shared/go/repeated-literals.md](../shared/go/repeated-literals.md)

[shared/go/service-language.md](../shared/go/service-language.md)
[shared/go/layers.md](../shared/go/layers.md)
- Errors to callers: only `finerr` constructors (`finerr.NotFound()`, `finerr.LimitExceeded(resetsAt)`).
  `status.Error`, `status.New`, `errdetails.ErrorInfo` are forbidden by the linter; an internal refusal is a bare
  code through `bare()` in go-grpc/server. A new client reaction needs a new code in `contracts` first. A
  handler may return a `finerr` error wrapped with `%w` or any other error: the interceptor sends the caller the
  unwrapped status or a bare `INTERNAL` (`CANCELLED` / `DEADLINE_EXCEEDED` for context errors) and records only safe event/code/reason, omitting raw errors and panic payloads (`docs/server.md`, step 10).
[shared/go/identity.md](../shared/go/identity.md)
[shared/go/sql-construction.md](../shared/go/sql-construction.md)
- Transactions (FIN-240): `postgres.DB` delegates to go-postgres; each pool owns its Manager.
  Auth idempotency, auth/Start repositories, guard, publisher, limiter store and immediate fake
  confirmation use the dedicated auth DB. Never reuse an ordinary-pool repository inside that
  transaction: foreign contexts fail closed. Callback reports and independent IP attempts retain
  the ordinary pool. SessionTransactions selects the verified endpoint's outer mapper; inner
  usecase Run joins without installing a mapper. Profile RunGrant alone maps consent constraints.
  Match SQLSTATE and constraint together; preserve unknown causes and never expose PgError.Detail.
- Database: SQL with parameters only (`$1`), table and column names are constants. A usecase opens the transaction
  with `db.Run`; repositories take `db.Writer(ctx)` / `db.Reader(ctx)`; no calls to other services inside `Run`.
  Migrations follow `docs/migrations.md` (two releases for an incompatible change, `CONCURRENTLY` alone in a file).
  The schema holds only primary keys, unique indexes, foreign keys with their cascades, NOT NULL and defaults: no
  CHECK, EXCLUDE, triggers or functions (owner's decision of 19.10.2026, FIN-112). Formats, state rules and
  notifications are code; `docs/schema.md`, «Инварианты в коде сервиса», lists them.
- Clients of other services: `client.Dial` with `Retry` listing only reads and methods idempotent by construction;
  the context carries the deadline.
- Time: `app.WithClock` supplies one business clock (default `time.Now`) through assembly to verification,
  sessions, repositories, profile/deletion retention, guards, event publishers, local fake provider and public
  `expires_in` mapping. Zvonok local admission/receive timestamps use this clock too; provider-created remains
  an authenticated remote value and must agree within the fixed tolerance. Signing, `WithLimitClock`, polling coalescing, elapsed HTTP
  durations and rolling-outcome reports retain their documented clock boundaries. Admission repositories sample this function after blocking PostgreSQL
  locks/writes; do not replace it with a timestamp captured before the wait.
  "now" in business logic comes from an injected clock (`func() time.Time` or an interface passed by `wire()`),
  never `time.Now()` inside a usecase or repository query: tests pin the date, and month and year boundaries must be
  testable. Calendar days and months are computed in the user's profile time zone (grpc-api.md 8), never in
  `time.Local` or the server's zone; `now()` in SQL only for technical columns (`created_at`, outbox schedule).
  Durations for metrics and timeouts may use `time.Now()` / `time.Since`.
[shared/go/money.md](../shared/go/money.md)

## FIN-364 registration evidence

Start uses contracts/gen/go v0.7.0: separate age/PD declarations, all gates after key/limits/busy.
Durable phone_consent_receipt commits before provider transfer; it has no account/request cascade.
Receipt acceptance/age/IP/version are immutable and applicant-only until verified ownership.
Unknown deadline comes from PHONE_VERIFICATION_UNKNOWN_TIMEOUT (default5m, startup1s..5m),
captured once. Dispatch marker+first_dispatch_at atomic; one Create before dispatch_not_after,
then only read-only Recover. Unknown deadline releases phone with accepted late-duplicate risk;
terminal old key cannot repeat within original24h, evidence survives end+24h separately.
Linked evidence survives deletion/revoke3years. No providerName branching in usecases.
Admission/binding/open/positive conservative remaining are atomic; unique provider/campaign/ID
covers live/archive. FIN-583 skips the history read before Zvonok confirm and accepts
an unbound pending call from confirm with its original expiry. Recover keeps its
dispatch window. Zvonokε1s splits declared/public/busy; fakeε0. Terminal original dispatched
provider duplicate caches429false until retry_at, then500false; predispatch busy keys keep usual
cache semantics. Old pending/results without receipt invalidated by000005; established sessions
persist even before first Refresh. FIN-595 permits one Zvonok confirm retry after 200 ms only
when the original dispatcher did not receive a complete HTTP response inside its existing budget.
Recover remains read-only, and Register uses the accepted consent version.

## Tests

[shared/tests/service-scope.md](../shared/tests/service-scope.md)
[shared/tests/service-integration.md](../shared/tests/service-integration.md)
[shared/tests/service-api.md](../shared/tests/service-api.md)

Also:

[shared/tests/service-bug-fixes.md](../shared/tests/service-bug-fixes.md)
- The measurable gate is at least 80% of all production statements independently in unit, integration and API
  suites. The same `-coverpkg=./...` denominator includes generated production code and `.go` test helpers;
  no exclusions to reach the threshold. Name every test `TestUnit*`, `TestIntegration*` or `TestAPI*` by its
  actual boundary, and every fuzz target `FuzzUnit*`, `FuzzIntegration*` or `FuzzAPI*` (its seed corpus runs
  in that suite); `make test-names` rejects any other `Test`/`Fuzz` name and any `Example…`, which would run
  outside all three suites (FIN-290). Direct handlers on fakes are unit; full-assembly jobs without public RPC are integration.
  Coverage percentage never substitutes for the use-case review.

## Checks

Run `make test` and `make lint` before pushing. `make cover-unit`, `make cover-integration`, `make cover-api`
run independent race-enabled uncached suites with an eight-minute test timeout. `make cover` runs every suite,
then the supplementary union. All require `jq`; integration/API need PostgreSQL 18 (Docker or TEST_DATABASE_URL).

[shared/checks/service-scripts.md](../shared/checks/service-scripts.md)

Use pinned `go-test-coverage/v2@v2.23.0`: total >=80 independently for unit.out, integration.out and api.out.
Owner accepts its one-decimal rounding (79.95% passes as 80.0%). The old changed-line metric and custom parser
are removed. Built-in comma-separated profile merging produces combined coverage, never a substitute for
one failed suite. A JSON Go-test log must contain an actual passed test; missing, empty and header-only
profiles fail before analysis. Skipped or failed Test events fail the execution guard; `make test-names`
rejects Test/Fuzz names outside the three selectors (`^(Test|Fuzz)<Suite>`) and any Example. CI=true makes missing PostgreSQL fatal. CI retains the required `go` job,
collects all independent outcomes and fails if any gate fails. Private infra stores logs, profiles and built-in reports;
open its exact run through the source relay summary.
Forks need no PR-write permission. README documents the boundaries and outstanding baseline gaps.

## Workflow

[shared/workflow/service-branches.md](../shared/workflow/service-branches.md)
- After the PR is open and all planned changes are pushed, request a review with one PR comment in Russian addressed
  to both reviewers; it starts with `@codex @claude`:

[shared/workflow/service-request.md](../shared/workflow/service-request.md)

[shared/workflow/review-integrations.md](../shared/workflow/review-integrations.md)
<!-- local-only -->
  - Claude review is requested only once `.github/workflows/claude.yml` is on `main`: its comment-triggered
    workflow runs from the default branch. Codex review is independent and is requested whenever its
    GitHub integration is available.
  - Replies in threads and other comments never mention `@codex` or `@claude`: any mention with text starts them
    again.
- Waiting for the review: react to the PR's GitHub events when the session receives them; otherwise check 3 minutes
  after the request, then every 2 minutes. A reviewer has answered when it posted its review or summary for the
  latest commit; for Codex (`chatgpt-codex-connector[bot]`) «Didn't find any major issues» or a 👍 without a comment
  also counts, only for the latest request/current commit. If Codex has no result after 5 minutes, request it
  again on the current SHA; repeat every 5 minutes until a result, an explicit integration error or the owner's
  stop command. Running and the eyes reaction are not results; no 15-minute cutoff applies to Codex.
  Other reviewers silent for 15 minutes: report that in the PR and to the owner, then stop waiting for them.
  The cycle ends when the requested reviewers answered the latest request and no thread is open (or their
  explicit error/allowed timeout was reported). Follow the owner's choice of reviewers for the session.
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
- Secrets: tokens and DSNs only in headers, files or `*_FILE` variables, never in logs, metric labels, URLs or error
  texts. Owner-approved FIN-139 exception: authenticated Zvonok V1 GET reads put public_key
  in query as documented; the pinned HTTPS client refuses redirects and never exposes URLs
  or remote error text. Creation keeps the key in the multipart body; the masking list in `docs/server.md` covers new secret metadata or fields.
[shared/review/sql.md](../shared/review/sql.md)
[shared/review/consent.md](../shared/review/consent.md)
- Dev and test hooks (`insecure-dev`, dev verifiers, reflection, fixtures) cannot be enabled in `stage` or `prod`.
[shared/review/uploads.md](../shared/review/uploads.md)
- New dependencies: flag a new library that gets network, storage or data access, so the owner decides on it.

### Tests

The criterion is not a percentage of lines but whether the use cases of the changed functionality are covered; the
80% per-suite total-statements target in Tests is the author's minimum, and meeting it does not settle this check. For
each behaviour the PR adds or changes:

[shared/review/service-use-cases.md](../shared/review/service-use-cases.md)

### Checklist

[shared/review/service-checklist.md](../shared/review/service-checklist.md)
- A new client-facing error goes through `finerr`; a new reason or metadata key exists in `contracts` first.
[shared/review/object-access.md](../shared/review/object-access.md)
- A new migration follows `docs/migrations.md` and passes squawk and up → down → up.
- A new metric has bounded labels and is listed in `docs/server.md`; a new setting is declared in `Vars` and the
  tables of `docs/config.md` are regenerated, not edited by hand.
- Each suite independently meets the 80% total-statements target; lower coverage is explicitly reported as incomplete.

## Renovate automation

[shared/renovate/automation.md](../shared/renovate/automation.md)

FIN-216 public-number metrics are the explicit exception to fixed-only label values:
only provider-owned callback numbers, capped at 256 per process, then `other` plus an
observable overflow gauge. Caller phone numbers and call IDs remain forbidden labels.
Rolling 24h gauges come from primary, do not sum replicas. Exact public numbers in the
bounded outcome report are aggregate logs, not a per-request event audit. See docs/zvonok.md.

## Stage artifacts (FIN-148)

[shared/stage/publisher.md](../shared/stage/publisher.md)

[shared/stage/workflows.md](../shared/stage/workflows.md)

## Shared Go CI (FIN-372)

[shared/ci/service-inputs.md](../shared/ci/service-inputs.md)

[shared/ci/lint.md](../shared/ci/lint.md)



## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)

[shared/ci/service-tooling.md](../shared/ci/service-tooling.md)
