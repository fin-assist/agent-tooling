<!-- GitHub repository 1424429483 at 3c8a49cd926a8b34b766754c38f97804b8fb3d95 -->
# Instructions for code agents

`bank-bff` is the stateless HTTP backend for frontend of «Понятные финансы», adapted from
`fin-assist/go-service-template` main 6ea35ce (FIN-246) in FIN-261. Read README.md first.
FIN-268 (FIN-331) serves 14 public REST/SSE operations of auth, consents, profile reads/assistant
consent and the assistant; FIN-342 adds six import operations, FIN-361 adds PATCH/DELETE profile
and FIN-360 adds analytics/period reads. FIN-359 completes operations, categories and regular-payment dismissals
(31 operations after FIN-416, docs/server.md). FIN-656 adds two temporary RuStore review login operations.
FIN-666 adds four passkey operations: protected registration and anonymous authentication.
Unknown paths/methods answer 404.
Do not invent REST fields, RPCs or error codes.
Contracts live in `fin-assist/contracts`: docs/api.md, openapi/openapi.yaml, docs/grpc-api.md.
The owner's latest decision and contracts take precedence over copied template assumptions.

## Repository map

- cmd/bank-bff: serve command, logger, exit status, SIGINT/SIGTERM.
- internal/app: explicit assembly of public and operational HTTP listeners and bounded shutdown;
  api.go builds the public API (embedded contract, go-identity Assembly, go-grpc peers) before bind.
- internal/rest: request ID, gates (MAINTENANCE, X-Client-Version), auth, body limit and kin-openapi
  request validation, finerr.ToREST translation and whole-request retry safety, SSE pump/limits, metrics and access log.
- internal/endpoint: the 37 operations, REST <-> gRPC conversion; internal/catalog: user_message and
  severity texts (FIN-225); internal/apispec: embedded openapi.yaml copy with its contracts commit.
- internal/testpeer: test infrastructure only — bufconn fakes of user/assistant/statements/analytics, keys, contract checks.
- internal/config: all environment settings in Vars; docs/config.md table is checked by tests.
- internal/maintenance: the live maintenance gate and its poller; internal/adapter/varioqub: the
  client of the Varioqub server flags (protobuf over HTTPS).
- internal/ops: private health/readiness and Prometheus Go/process metrics.
- docs/server.md and docs/testing.md: lifecycle and test scope.
- Dockerfile, compose.yaml, deploy/systemd/bank-bff.service: packaging and stand example.
- Makefile, .github/workflows/ci.yml, .github/workflows/qase90.yml, .finassist-ci.json: relay checks and shared lint profile.
- .github/workflows/codex-cli-review.yml:
  Shared review with optional owner focus. One workflow runs read-only review on the
  restricted macOS runner and publishes inline findings from a separate GitHub-hosted job.
- docs/codex-cli-review.md: operating instructions. The shared workflow, request and
  publication checks and their tests live in fin-assist/agent-tooling.
- CHANGELOG.md, docs/releasing.md, .github/workflows/release.yml, scripts/changelog.py: service releases.
- .github/workflows/deploy-stage.yml, .github/workflows/rollback-stage.yml: manual stage operations on protected main.
- .github/workflows/deploy.yml: manual request to deploy protected main. See the production section in README.md.
- renovate-base.json, renovate.json, .github/renovate-policy.json, scripts/test_renovate_shared.py:
  reviewed baseline, signed metadata and local delegate to go-ci/main common/renovate/ (docs/renovate-policy.md).

Keep README, AGENTS and docs current in the same PR. Code, comments and commits are English;
docs and PR title/body are Russian. Every exported identifier has a doc comment.
Use standard library net/http, slog, errors and testing; no frameworks, ORM, DI container,
third party logger or assertion/mocking library. A dependency needs a concrete reason in the PR.
Small interfaces are owned by their consumer, with explicit wiring. Usecases do not import adapters.
Shared Go infrastructure belongs in tagged fin-assist libraries; do not copy their internals.
Stateless BFF has no PostgreSQL, migration command, incoming gRPC server or business jobs. The only
background loops are go-identity Assembly.Run key refresh and, when VARIOQUB_APP_ID is set, the
maintenance flag poller (FIN-710); both start after bind and stop with listeners.
ENV=dev builds no public API (NewAssembly refuses dev): no auth bypass. Pre-stream SSE failures are
JSON; streams extend their own connection deadlines and have their own deadline and caps.
Add an infrastructure dependency only for a real endpoint/usecase; no dummy code for coverage.

The embedded OpenAPI and contracts/gen/go v0.15.0 use the FIN-664 revision c87d3f7. FIN-400 supports all_time; nested tile groups and chart actions remain opaque Struct data. Typed BlockAction period/period_key project optional period/date. The assistant service produces calendar-only analytics chips. BFF maps their fields without checking period keys (FIN-878). FIN-342 REST retryable is service RequestRetryInfo (or explicit local transport permission) AND
the declared safety of the entire REST operation; an unknown keyed POST replay window stays false.
Do not infer permission from an error code, HTTP status, RetryInfo, text or UUID. Nested result Status
is decoded only by finerr.DecodeResultStatus: valid canonical reason wins, present-invalid never reads
legacy code, absent uses the legacy adapter. Result retryable is the service's separate new-attempt
permission, including false. Do not detect assistant capability from legacy text or proto3 bool.
Rollout/rollback prerequisites are in docs/config.md; import routes use STATEMENTS_GRPC_ADDR and six StatementsService RPCs.

FIN-364: all four StartPhoneVerification REST fields are structurally required; copy consent/version/age assertions exactly to RPC. False booleans and outdated nonempty versions are USER policy after key/rate-limit gates, never local true checks before RPC. Receipt timestamps, account binding and provider calls are USER-owned. Only the existing trusted-proxy-derived x-client-ip is receipt metadata; never forward arbitrary HTTP X-Client-IP, client clocks or user agent. Register passes its original receipt assertions without fetching the current document. No hidden Start RPC retry or BFF receipt cache; all POST retryable remains conservatively false without proof of the key window.

FIN-656: GET and POST /v1/auth/review-login are anonymous and forward to USER with the normal service identity and trusted client IP. POST requires a UUID idempotency key and rejects duplicate JSON names. USER owns availability, limits and authentication. Do not retain, log or trace the credential body, including on decode or validation errors. The review POST must never be automatically retried, and its responses use no-store.

FIN-666 requires an idempotency key on all four passkey POSTs and bearer authentication only on the two registration operations. Completion bodies have a fixed 64 KiB wire limit. Reject invalid or ambiguous JSON before forwarding the original bytes to USER. Keep passkey payloads and tokens out of diagnostics. All four RPCs stay outside the transport retry allowlist. USER owns WebAuthn verification, the session and challenge lifecycle, rate limits and keyed outcomes.

FIN-147 supersedes the FIN-521 consent-specific retry. GetConsentDocument and GetProfile share the user connection and the standard go-grpc UNAVAILABLE retry policy. Preserve verified identity and request metadata on every attempt and keep mutations out of transport retries. A silent peer can exhaust the five-second unary deadline. Node-loss recovery is verified by FIN-147 at the routing layer.

FIN-431/FIN-432: an assistant chart point without bounds retains its value/range with partial coverage and absent data dates. Cover representable chart and row values in automated tests of history, snapshots and block events (FIN-878). Opaque analytics Struct data is unchanged. Encode ordinary JSON before committing success; encoding failures return generic INTERNAL_ERROR with retryable=false, never raw data or an empty 2xx body. Transport write failures after commit cannot be rewritten.

## Security

- Keep operational endpoints on their own private listener; never attach metrics, readiness or
  pprof to the public mux. Production ingress exposes only PUBLIC_ADDR and terminates TLS.
- No public business route exists until its request contract validation, authorization, rate limits and
  failure mapping are implemented together. Do not add a dev authentication bypass.
- User identity comes from verified credentials, not an input user_id. Propagate only verified
  identity and explicitly allowlisted metadata to internal services. Error translation follows
  finerr and contracts; unknown internal failures are generic 500, never raw error text.
- Secrets, tokens, personal data and request bodies stay out of logs. No user_id/free-text metric labels.
- All listeners have header/read/write/idle limits. Future uploads/SSE require contract-specific
  limits and tests; do not silently reuse unary limits for long streams.
- Bind both listeners before readiness and, with a public API, require fresh user verification keys. On bind failure release the other listener. Drain on SIGTERM,
  bound shutdown and close active connections after timeout. Readiness drops before shutdown.
- CI untrusted input never becomes shell code; fork PRs have no comment write permissions.

## Writing Go code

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

## SQL construction in Go

If a future task introduces SQL, fixed-structure queries use plain SQL with parameters ($1, $2, …).
Use github.com/Masterminds/squirrel only for dynamic query structure (optional predicates/columns),
with PlaceholderFormat(sq.Dollar). Values remain parameters; identifiers/structure are constants
or explicit allowlists. Changing values alone is not dynamic SQL. Explain a builder limitation
beside any necessary manual construction. No SQL or database is needed in the current BFF.

## Tests

All new logic has unit tests without network or database. Integration tests use real transports
and dependencies. API tests send real HTTP through the full BFF command/assembly; direct handler
calls are unit tests. Each future REST endpoint must have API tests against openapi.yaml using
kin-openapi, success and every contract error, authentication, idempotency, headers and SSE as
applicable. Peer services use transport fixtures on bufconn, not mocked generated clients.

FIN-238: each of unit/integration/API independently requires >=80% statements of the same whole
production module, using the CI-pinned `go-test-coverage` with agreed 79.95% -> 80.0% rounding.
No excluded packages/helpers/generated files for percentages. Combined is informational only.
Test names start TestUnit…, TestIntegration… or TestAPI… (fuzz targets FuzzUnit… etc.); make test-names
checks race-enabled Test/Fuzz/Example inventory before each collector and rejects Example (FIN-290).
Legacy scenarios in internal/app/scenarios_test.go are shared: integration assembles
newPublicAPI behind httptest, API runs app.Run; every response is validated with testpeer.Contract.
New FIN-368/FIN-339 source/encoding flows are explicitly API-only helpers without a starter
parameter. Their integration tests compose transport/mapper or HTTP/JWT/rest/probe-RPC
components separately and never call the full public API assembly.
Existing jq guards reject empty/skipped/failed suites and absent, empty, header-only or zero-statement profiles. Missing coverage fails required go; no service N/A.
Network/TCP tests must actually bind and exchange HTTP; permission errors are failures, not skips.
This stateless scaffold requires no PostgreSQL. Future real database functionality must use real
PostgreSQL18 for integration/API tests and must not turn missing dependencies into successful skips.

## Workflow

[Local tests and reviewers](../shared.md#local-tests-and-reviewers)

Branch from fetched main, PR to main. Titles/descriptions are Russian and reference the FIN issue.
Run `make lint` and the affected tests. CI enforces independent coverage gates. Toolchain comes
from go.mod; GOTOOLCHAIN=auto downloads it. Python workflow tests require Node.js20+ in PATH.
No UI test execution is authorized.
Before review, make separate Security and Tests passes. Use this scope for the GitHub Codex request:

Проведите ревью этого PR по Code Review Rules в AGENTS.md, включая Security и Tests.
  Для GitHub Codex перед содержательной проверкой выберите минимальный набор навыков из https://github.com/fin-assist/agent-tooling/blob/main/skills/repositories.md,
  прочитайте выбранные файлы SKILL.md из той же ревизии agent-tooling и примените подходящие к изменению проверки. В сводке укажите названия
  применённых навыков, если применяли их; отсутствие навыка не отменяет обязательных проходов.
Замечания — на русском, inline на изменённых строках. Особое внимание: <риски изменения>.
Не придирайтесь к стилю и выбору имён. Замечания к формулировкам в документации
и комментариях оставляйте, только если они неверно или неоднозначно описывают
поведение системы.

Never merge without the owner's explicit command. Do not change protections or suppress red checks.
Tags are created only by the owner; release publication, image publication and deployment are separate.

## Code Review Rules

[Shared review rules](../shared.md#shared-review-rules)

Skip style nits and personal naming preferences. Comment on wording in docs
and code comments only when it misrepresents behavior or makes it ambiguous.

### Go constants (FIN-421)

Check repeated literals and the layer owning each constant: reuse across layers belongs at the domain level;
reuse within one layer belongs in that layer. Check the uses and imports, not just the declaration name.
Use the domain definition and independent test expectations in Writing Go code above.
Do not merge constants of different meanings merely because the values match, or demand unrelated legacy cleanup.

### Existing mandatory review passes

Report verified findings inline in Russian. Make separate Security and Tests passes.
Security: authorization boundaries, private operational listener, no data leakage, bounded HTTP and
shutdown, startup failure cleanup, trusted metadata, safe CI and fork permissions.
Tests: meaningful behavior coverage at all three levels; real HTTP API and transport dependencies;
negative startup/shutdown scenarios; unchanged strict guards and independent total80.
All 37 FIN-268/FIN-342/FIN-361/FIN-360/FIN-359/FIN-416/FIN-656/FIN-666 contract operations exist; do
not treat passing tests as implementing unimplemented contract operations. Each served operation needs
API tests for success, its declared errors, token, Idempotency-Key, schema, client version and SSE.

## Stage artifacts (FIN-148)

`scripts/stage_artifact.py` retains the local binary-extraction CLI. FIN-524 builds and packages the tested image in private infra; source workflows do not upload private artifacts. The private publisher requires exact successful source and broker push attempts before scanning and publishing service/stage OCI. `docs/stage-artifacts.md` describes digest/provenance validation. An image, stage bundle, successful CI, release or tag alone is not authorization to deploy. Only the owner or an operator explicitly authorized by the owner for the specific production release may initiate deployment. Agents must obtain that explicit production authorization before dispatching Deploy production. Manual production deployment uses `.github/workflows/deploy.yml` with `workflow_dispatch` on protected main and the reusable `fin-assist/go-ci/.github/workflows/shared-production-deploy.yml@main`. Manual rollback uses `.github/workflows/rollback.yml` and `fin-assist/go-ci/.github/workflows/shared-production-rollback.yml@main`. Keep both caller paths and reusable workflow references in sync with dispatcher validation. Store the go-ci Actions Write dispatch credential only in the main-only `production-request` Environment.

Stage has separate protected-main workflows `.github/workflows/deploy-stage.yml` and `.github/workflows/rollback-stage.yml`. They call the shared `go-ci` stage workflow through the main-only `stage-request` Environment. The deployment report is linked from each service workflow run. See the [stage runbook](https://github.com/fin-assist/infra/tree/main/stage#service-actions-fin-540).

## Analytics reads (FIN-360)

`ANALYTICS_GRPC_ADDR` is required in stage/prod. Both analytics reads are protected, bounded unary calls,
retry-safe only with explicit service advice. The service chooses periods, blocks, texts and states;
BFF forwards `date` as `period_key`, `supports` and `exp`. Unknown request period/transfer codes and malformed
`type@positive-int32`/`key:variant` syntax fail with 400. Unknown primitive/status/reason/action strings and
Struct data pass through unchanged; do not inspect or rewrite nested data. FIN-503 forwards open help tags and
help order on blocks; their values are not checked (FIN-878). BFF passes empty lock text and empty currency as is;
the client shows «Пока недоступно» for an empty lock text.

## Operations (FIN-359)

Operations/Categories/RegularPayments clients share STATEMENTS_GRPC_ADDR with imports. A known filter's
presence selects SearchOperations; before+filter and all_time+from/to fail before RPC. Search alone has a
10s deadline and a 16 MiB receive limit; other new calls keep 5 s/default 4 MiB. Cover operation kinds,
statuses and typed timestamps in contract tests. List projections omit details and spoken account fields.
Details keep service text, currencies and exact RFC3339Nano timestamps.
PATCH category and PUT/DELETE dismissal are assignments, replay-safe only with explicit service advice.
Their transport calls are never automatically retried by BFF: an applied split/join can replace the request
ID and a lost response must not turn into NOT_FOUND from a hidden replay. This BFF exception preserves
results even though grpc-api.md §6/9 permits retries of construction-idempotent effects in general.
No financial calculation, pairing, category choice or tenant authorization moves from the service to BFF.

## Assistant source freshness (FIN-368)

FIN-368: source conversion preserves open `unverified`/`time_zone` codes and ready Russian fallback text in history, snapshots and source events. Internal revision vectors never become REST fields.

An unmapped gRPC freshness enum also produces `unverified` with its ready text, including mixed known/unknown reasons. Empty `changed_since` is reserved for confirmed equality. The new full public source/encoding flows are API-only; component integration composes neighbor gRPC/source mapping or HTTP/JWT/rest validation with a probe RPC, without the full public API assembly.

The canonical OpenAPI validates examples and defaults. The admission guard rejects unsupported, empty or repeated Content-Encoding before JSON body reads on the seven FIN-339/FIN-657 operations and both passkey completion operations. Invalid encoding requests connection close and skips the application drain. Auth, gates and other body/upload policies retain their order.

## Shared Go CI (FIN-372)

FIN-524 uses `shared-remote-ci.yml@main` for both ordinary CI and the separate Qase 90 pipeline.
Only the trusted relay executes in this repository. Infra prepares private inputs and executes
service code without source-reader credentials; bundles, coverage and images stay private there.
The relay binds repository, source SHA/run/attempt, shared SHA and exact broker result.
Source facade jobs fail on an unsuccessful relay, unaccepted result or stale attempt.
Keep the existing go/lint/image names and the absence of a migrations gate for stateless BFF.
FIN-515 keeps tidy/vet, script tests, sequential unit/integration/API with independent total80,
and combined coverage in one private execution job `go`.

Qase 90 stays a separate workflow and result named `Qase 90 cross-service`, using relay mode
`qase90`, the existing neighbor SHA pins, PostgreSQL 18 and its 15-minute execution budget.
The same `scripts/qase90.py --prepared` runner validates both neighbor bundles and runs the
unchanged cross-service scenario. Never restore source-side private-input uploads or publication.
To repeat a run locally, set `FINASSIST_CI_REVISION` to its reported SHA.

Shared lint and script tests require Python 3.11+ with PyYAML.

`.finassist-ci.json` declares the lint profile and overrides. CI uses protected `go-ci/main` and records the resolved SHA for each run. `make lint`, `make fmt`, `make lint-config` and `make lint-migrations BASE_REF=origin/main` resolve that source with `scripts/common_ci.py`; generated linter configs live in ignored `.finassist-ci/generated/`. Do not restore copied root linter configs. Preserve coverage/test/API/security gates. bank-bff declares squawk_smallint: false; the smallint exception belongs to bank-statement-data only. Review and revert shared CI changes in go-ci PRs. Details: https://github.com/fin-assist/go-ci/blob/main/docs/shared-go-ci.md.



FIN-411: REST analytics/periods accept rolling_year and rolling_quarter, pass the exact request and both transfer modes to analytics, and preserve opaque financial blocks/edge ranges unchanged. Check in API tests that singleton keys match their period type and navigation is absent. Cover the assistant service’s calendar-only analytics chips in API tests (FIN-878). Canonical contract is d827664 / gen/go v0.9.0; rollout analytics → producer → BFF/Android, no deployment in this PR.

## FIN-416 analytics updates

After BSD has committed, Apply failures are translated with Call.FailAs: only authentication401 remains a client refusal; all other failures are500 with valid service retry permission preserved. Code-specific waiting fields are not copied to INTERNAL_ERROR. Keep block data opaque.

For PUT dismissal, check both responses in automated tests only (FIN-878).
- Verify that BSD returns the authenticated user's projection for the requested parameters,
  that the target is positive and that the projection fits the 3 MiB limit.
- Verify that analytics returns the requested period, transfer mode and target calculation version.
  Updated insight_card/tile_group and ready/tentative/default-ready blocks must include data.

Canonical contract: FIN-418/FIN-420, gen/go v0.11.0 / merged60fa09c. PUT dismissal requires a single date=YYYY-MM and transfer_mode before any effect; pass params to BSD once and forward the unchanged MetricProjection and target to ApplyRegularPaymentDismissal. Analytics composes only that source result; it does not read a regular snapshot or BSD. Unknown protobuf fields are preserved. Return200 with complete blocks and required_calc_version; never a receipt-only success or local financial arithmetic. Each child call has its own bounded deadline and is never implicitly replayed. Service retry permission is combined with the proven construction-idempotence of both assignments. A new unavailable month is BSD400 date/OUT_OF_RANGE without a write; only an already saved assignment with unavailable context is BSD canonical422 ANALYTICS_CONTEXT_UNAVAILABLE with truthful saved-change text and retryable=false; restore remains204.

GET analytics forwards required calculation including has_data=false. Preserve actual source time_zone in analytics, period lists, block updates, chart pages, import config/complete and operation lists. Cover required source zones in API tests. No profile lookup/default substitution. Historical offsets containing seconds are rendered inUTC (same instant), with source IANA preserved. Blocks/help_text and nested tile data remain opaque.

Under FIN-881, `GET /v1/analytics` forwards optional `chart_limit`.
`GET /v1/analytics/charts/monthly_chart` forwards one or more of `limit`, `offset`, `transfer_mode` and `revision`.
The legacy request remains separate for installed clients. The BFF passes through the block, the source
`time_zone` when present and service errors without recalculating or inspecting financial points.

Import config forwards optional inclusive period_from/period_to strings; BSD owns pairing, order, today and IANA boundaries. Empty/repeated scalars retain exact FIN-418 violation codes. Rollout: analytics, then BSD/BFF, then Android/mock; deployment is separate.

## Renovate controller (FIN-447)

The exact-true gate keeps the controller disabled before Environment admission, credentials and API access.
Activation is a separate owner operation after bootstrap, main-only Environment and strict owner-only
main and renovate-policy protection checks. Never bypass a guard or enable native auto-merge.
FIN-504 targets main and batches ordinary updates weekly. Automatic CI-triggered runs are scoped to Renovate PRs.
After CI on main, manually reconcile changes to the reviewed baseline.
Required dependency checks are go, lint, image, Renovate policy tests and Renovate runtime contract.
The baseline preserves manual Go compiler/toolchain updates and the shared Go CI pin group; changes to
the copied bootstrap still require human synchronization and stay outside bot-only automatic handling.
The CI job runs real Renovate runtime/metadata fixtures with the pinned lock, without install scripts.
Only signed bot-only dependency PRs may be merged by the controller; human PRs still require owner merge.

[Renovate configuration](../shared.md#renovate-configuration)

[Go service tooling](../shared.md#go-service-tooling)
