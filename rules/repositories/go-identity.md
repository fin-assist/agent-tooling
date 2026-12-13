<!-- GitHub repository 1424617150 at 4a78f19a72ca719f5db6ddcf44e9bb7f3a628580 -->
# Instructions for code agents

The `identity` Go library of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank,
operations, analytics, LLM assistant), FIN-119, made from `fin-assist/go-library-template`. The Go services
(made from `fin-assist/go-service-template`) import it at a tagged version. Read by Claude Code (through
`CLAUDE.md`) and by Codex. This file is the orientation map: read it and `README.md` first, then open only what
the task touches.

[Go library conventions](../shared.md#go-library-conventions)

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

[Go library build](../shared.md#go-library-build)

[Go library principles](../shared.md#go-library-principles)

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

- Code, comments, identifiers, commit messages — English. `docs/*.md`, `README.md`, `CHANGELOG.md`, PR title and
  description — Russian. A doc comment on every exported identifier, saying what the caller must guarantee
  (inside a transaction, on the primary, after the identity interceptor) and which errors come back.
- **No process-wide state.** The service passes everything in: `*slog.Logger`, `prometheus.Registerer`, the clock
  (`func() time.Time`), settings in an options struct with documented defaults. No `init()` with side effects, no
  package-level mutable variables, no reading the environment. The principle is checked in review; by the owner's
  decision (FIN-322) lint checks only its core, outside tests and `internal/pgtest`. `forbidigo` rejects the global
  logger (`fmt.Print*`, `print`/`println`, package-level `log` and `slog` functions including `log.Default`/`SetOutput`
  and `slog.Default`/`SetDefault`/`With`), the global metrics (`prometheus.MustRegister`/`Register`/
  `DefaultRegisterer`/`DefaultGatherer`, `promauto.New*`, `promhttp.Handler`), the global HTTP client and server
  (`http.DefaultClient`, `http.Get`/`Post`/`Head`, `http.Handle`/`HandleFunc`, `http.ListenAndServe*`), the global
  OpenTelemetry providers (`otel.Get*`/`Set*`), the environment and the process (`os.Getenv`/`LookupEnv`/`Environ`/
  `Setenv`/`Unsetenv`/`Clearenv`/`ExpandEnv`, `os.Args`, `os.Exit`, `os/signal`, package-level `flag` functions and
  `flag.CommandLine`), `os.Stdout`/`Stderr`/`Stdin`, `os.Chdir`, `runtime/debug.Set*` and `runtime.GOMAXPROCS`. A
  passed `*flag.FlagSet` from `flag.NewFlagSet` stays allowed; a read-only `runtime.GOMAXPROCS(0)` as the default of a
  pool-size option carries `//nolint:forbidigo` with the reason «read-only». `depguard` rejects even a blank import of
  the packages with init side effects: `expvar`, `net/http/pprof`, `golang.org/x/net/trace` (handlers on
  `http.DefaultServeMux`), `github.com/golang/glog`, `k8s.io/klog` (global loggers), `go.uber.org/automaxprocs` and
  `github.com/KimMachineGun/automemlimit` (runtime tuning). Injected forms stay allowed: `promauto.With(reg)`,
  `promhttp.HandlerFor`, `InstrumentMetricHandler(reg, …)`, methods of a passed `*slog.Logger`, `Registerer`,
  `*http.Client`, `TracerProvider` or `MeterProvider`. Other ways to reach process-wide state are not lint rules and
  are not review findings about lint bypasses; review checks the principle itself.
  `scripts/test_lint_policy.py` runs the pinned linter (`common/versions.json` at the manifest SHA) on a hermetic probe
  module, for linux and windows: every forbidden and allowed form, chains such as
  `prometheus.DefaultRegisterer.MustRegister(c)` or `log.Default().Printf` and an aliased import are reported by their
  first identifier. The probe's versions follow one rule (`expected_pin`): a module in `go.mod` gets max(`go.mod`, its
  hand pin) exactly; a module absent from `go.mod` gets its hand pin (`HAND_PINS`, only for modules the probe imports),
  which tidy may raise but never lower; `FROM_GO_MOD` modules follow `go.mod` exactly. Renovate does not read hand pins.
  This module does not depend on OpenTelemetry, so the probe's otel modules are hand pins here and `FROM_GO_MOD` is empty.
- **The service owns the transaction.** A library that writes together with the effect (idempotency, outbox,
  tombstone) takes it through a consumer interface — `interface{ Tx(context.Context) (pgx.Tx, bool) }`, implemented
  by `postgres.DB` of the service template — and returns an error when there is none, instead of writing outside it.
  It never commits or rolls back a transaction it did not open, and calls nothing over the network inside one.
- **Errors**: client-facing errors only through `finerr` constructors; `status.Error`, `status.New`,
  `errdetails.ErrorInfo` are forbidden by the linter; an internal refusal is a bare code built in one function with
  a nolint and its reason. Errors the service handles are exported sentinel values or types, checked with
  `errors.Is` / `errors.As`, and listed in the doc comment.
- **SQL construction:** write fixed-structure queries as plain SQL with parameters (`$1`, `$2`, … for
  PostgreSQL). Use [Squirrel](https://github.com/Masterminds/squirrel) (`github.com/Masterminds/squirrel`) only
  when assembling a query dynamically, such as optional predicates or varying column lists. Changing argument
  values alone does not make a query dynamic. This limited use is an approved exception to "standard library
  first". Parameterize values; keep identifiers and structural fragments constant or from an explicit allowlist.
  Use `PlaceholderFormat(sq.Dollar)` for PostgreSQL builders. If a dynamic query cannot be expressed by the
  builder, explain the limitation beside its manual construction and preserve parameterization.
- Database: SQL with parameters only (`$1`), table and column names are constants; tables are named
  `<library>_<name>` so they never collide with a service's. Migrations follow `docs/migrations.md` of the service
  template; a released migration never changes (`docs/releasing.md`, «Миграции»).
- Time: "now" comes from the injected clock, never `time.Now()` in logic or queries; durations for metrics and
  timeouts may use `time.Now()` / `time.Since`. Money: integer minor units (`int64`), never floats.
- Concurrency: an exported type says whether it is safe for concurrent use; a background goroutine is started only
  by a `Run(ctx)` the service calls (a `worker.Job`), stops when the context ends and never outlives it.
- Logs: `*Context` methods of the passed logger; no tokens, keys, DSNs, statement contents or assistant dialogue in
  logs or errors. Metrics: names `finassist_<library>_…`, help texts, bounded labels only — never `user_id`, an
  object ID or free text; the README lists them.
- Dev-only behaviour (a dev token source, a fake verifier) is a separate constructor the service can call only in
  `ENV=dev`, and the library documents that; it never switches on by itself.

## Tests

Every change comes with its automated tests in the same PR — not in a follow-up:

- **Unit tests — all new code.** Every new or changed function or method with logic has unit tests in its package:
  no database, no network, fakes of the interfaces the code declares; the main path and every branch and error the
  code handles.
- **Integration tests — all new functionality.** Every new or changed behaviour against its real dependencies:
  queries, migrations, transactions and locks against PostgreSQL (`pgtest.DSN`), not mocks of pgx; gRPC
  interceptors and clients through a real server on bufconn; background jobs through a real run. Every migration
  passes up → down → up (`migrations_test.go`).
- **Usage tests — the integration guide works.** The library is exercised the way a service uses it, by the steps
  of README «Внедрение»: its migrations applied by the service's rules, its constructor wired with a transaction
  manager like `postgres.DB`, its interceptors in a real gRPC server chain on bufconn, a call made with a generated
  client, and the status code, `ErrorInfo.reason` and metadata asserted against `docs/grpc-api.md`. An `Example…`
  function per main entry point shows the same code in the package docs.

Also:

- A bug fix comes with a test that fails without the fix and reproduces the reported case.
- Security-relevant behaviour (a forged or expired token, a foreign caller, a deleted user, a replayed request,
  hostile input) has negative tests: what must not happen is asserted — the handler did not run, no row was
  written, nothing leaked.
- Concurrent behaviour (two pods, a duplicate request in flight, a crash between steps) is tested for real: two
  connections, two goroutines released together, a transaction rolled back mid-way; no sleeps for synchronisation —
  wait on a channel or a condition with a deadline. Run with `-race`.
- Tests assert behaviour; a test that only executes lines or asserts on a fake it set up itself is not coverage.
- FIN-243 requires at least 80% of Go statements independently in unit, integration and consumer API suites.
  All three derive the same `-coverpkg` list from `go list -race ./...`, excluding only the exact package
  `<module>/internal/pgtest` by the owner's FIN-243 decision. Nested and similarly named packages remain included.
  Tests still run against `./...`, including the harness tests. An empty instrumentation list fails collection.
  No analyzer-only exclusions or other package/file exclusions are allowed.
  `go-test-coverage/v2` v2.23.0 enforces total80; its rounding accepts 79.95% as 80.0%.
  Combined coverage is an informational union, never a substitute for any individual gate.
- Name tests/fuzz targets `TestUnit...`/`FuzzUnit...`, `TestIntegration...`/`FuzzIntegration...` or
  `TestAPI...`/`FuzzAPI...`. Executable public Go examples belong to API. A race-enabled inventory runs before
  every collection and rejects unclassified tests. Existing compile-only examples remain compile-only.
- Unit tests have no database or network. Integration exercises real dependencies. API tests exercise public Go
  entry points as a service consumer; stateful API tests use real PostgreSQL in caller-owned transactions.
- Empty suites, skipped or failed actual tests, and missing/empty/header-only profiles fail. Missing PostgreSQL
  fails in CI. The small JSON/grep guard validates execution and profile inputs; it calculates no coverage.

## Checks

FIN-264: `scripts/api_check.py` snapshots remote tag identity before selecting the
release segment. An unpublished version uses its current first-parent same-version
segment; an already published tag anchors its historical segment. This distinguishes
retries from restoring a published CHANGELOG section after a revert, including typos.
Every unpublished version and every checked HEAD tagged with that version gets
-version against the previous release. Published development keeps the newest base.
Before/after tag SHA must agree. Publication during a check cannot substitute an
abandoned attempt or suppress an invalid verdict other than the pinned full
already-exists summary. Preparation branches, foreign/moved/deleted tags and remote
failures fail closed. Audited legacy pins bind exact module/version/SHA only; their remote tag must
exist even if absent locally, never treated as an unpublished candidate.
See `docs/releasing.md` and `scripts/test_api_check.py`; keep required api and read-only rights.

Run `make test` (or `make cover`), `make lint` and `make api` before pushing. The existing `go` CI job retains
module tidiness, vet, script and changelog checks, then independently collects and checks all three suites.
Each collection/check outcome must succeed. `api` remains the gorelease compatibility check, distinct from API tests.
Existing migration, lint, release and Renovate checks retain their purpose.

Workflows: every `actions/checkout` except `release.yml` and `claude.yml` sets `persist-credentials: false`, and a
`run:` script reads branch names and event fields from `env:`, never from `${{ … }}` in its text (FIN-301,
`scripts/test_workflow_hardening.py`, which checks the values decoded by PyYAML in `*.yml` and `*.yaml`).

### Coverage reports (FIN-243)

`make cover-unit`, `make cover-integration` and `make cover-api` collect fresh `*.out` and `*.jsonl` files and enforce
their respective threshold. `make cover` runs all three gates. `make cover-combined` uses the tool's built-in comma
profile union. CI saves profiles, execution JSON, native breakdowns and reports as artifacts and publishes a run
summary. There is no PR-writing token or custom coverage parser/calculator. Run script regressions with
`python3 -m unittest discover -s scripts -p 'test_*.py'`.

[Go library workflow](../shared.md#go-library-workflow)
- After the PR is open and all planned changes are pushed, request a review with one PR comment in Russian addressed
  to both reviewers; it starts with `@codex @claude`:

  ```
  @codex @claude проведите ревью этого PR по Code Review Rules в AGENTS.md, включая разделы Security, Tests и
  Compatibility. Замечания — на русском, inline на изменённых строках. Не придирайтесь к формулировкам документации и
  комментариев: замечание по тексту только если он искажает поведение кода. Особое внимание: <что именно и почему>.
  Перед содержательной проверкой выберите минимальный набор навыков из docs/review-skills/README.md,
  прочитайте выбранные файлы SKILL.md из текущего коммита PR и примените подходящие к изменению проверки. В сводке укажите названия
  применённых навыков, если применяли их; отсутствие навыка не отменяет обязательных проходов.
  ```

  - `@claude` — `.github/workflows/claude.yml` (runs from the default branch), Claude Opus 5.5
    (`claude-opus-5-5`, `--effort high`; FIN-204). Needs the Claude GitHub App and the `CLAUDE_CODE_OAUTH_TOKEN` secret.
  - `@codex` — the Codex GitHub integration under the owner's ChatGPT subscription. Its model is chosen by OpenAI
    and cannot be pinned from here; a pinned model would need the OpenAI API with per-token billing, which was
    declined (FIN-103).
<!-- local-only -->
  - Claude review is requested once `.github/workflows/claude.yml` is on `main`; Codex is requested independently when its integration is available. Comment-triggered Claude workflows run
    from the default branch.
  - Replies in threads and other comments never mention `@codex` or `@claude`: any mention with text starts them
    again.
[Review follow-up](../shared.md#review-follow-up)

## Code Review Rules

[Review skill selection](../shared.md#review-skill-selection)

[Mandatory review safeguards](../shared.md#mandatory-review-safeguards)

[Go constants in review](../shared.md#go-constants-in-review)

### Existing mandatory review passes

Read by `@claude` (through `CLAUDE.md`) and by the Codex integration, which looks for the `Code Review Rules` heading. Three areas get a
dedicated pass on every PR: Security, Tests and Compatibility. A flaw here is copied into every service that
updates the library.

### General

- Write all review comments in Russian (summary and inline). Identifiers and quotes stay as they are.
- Report only verified problems with a concrete failure scenario: which service, caller, request or data, what goes
  wrong. Skip style nits, naming preferences and wording of comments and docs unless the text misstates the
  behaviour.
- Weigh findings by the priorities of «Principles»: missing tests first, then clarity, then security beyond the
  mandatory rules, then performance; a performance finding needs a measurement or an evident cost, not a guess.
- Post each finding as an inline comment on the changed line. The summary lists what was checked, with a
  «Безопасность», a «Тесты» and a «Совместимость» part; «not affected» is a valid answer, with one line why.
- Check that the PR references its YouTrack issue, adds its `CHANGELOG.md` line including docs/test/CI-only changes
  (except bot-only dependency PRs of Renovate, FIN-211). A release PR checks the whole `git diff <last tag> -- go.mod`:
  every raised `go` directive or major of a shared dependency has a «Несовместимо» line, from its PR or added by the
  release PR; undescribed Renovate changes (`git log -p <last tag>..HEAD -- go.mod`) go under «Изменено». Also check
  that the PR updates `README.md` («Внедрение»), this file and `docs/` when it changes what they describe.

[Go library review criteria](../shared.md#go-library-review-criteria)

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

[Renovate for Go projects](../shared.md#renovate-for-go-projects)

[Go library CI](../shared.md#go-library-ci)

[Renovate configuration](../shared.md#renovate-configuration)
