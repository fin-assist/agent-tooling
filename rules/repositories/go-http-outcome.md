<!-- GitHub repository 1472981693 at 743f5396bc35a769b49020b46d443550a9c735e4 -->
# Instructions for code agents

`go-http-outcome` classifies external HTTP failures for «Понятные финансы» ([FIN-576](https://finassist.youtrack.cloud/issue/FIN-576)).
Initial classifier consumers are the Zvonok adapter in `user` and the AI Studio adapter in `assistant`.
Both import a tagged release. The root classifier uses Go’s standard library. The optional httpmetric package (FIN-623) uses Prometheus client_golang for outgoing REST/SSE metrics. There is no database or migration.
This file is read by Claude Code (through `CLAUDE.md`) and Codex. Start with this file and `README.md`.

The dashboard contract in `go-service-template` PR #97 fixes the cross-service metric names `finassist_http_*` and `finassist_sse_*` (FIN-623). These collectors use the cross-service prefixes as an exception to the library-specific prefix rule.

[Go library conventions](../shared.md#go-library-conventions)

## Repository map

| What | Where |
|---|---|
| Package documentation: what the library does, what it needs from the service | `doc.go` |
| Public API of the library | root classifiers (`outcome.go`), opt-in outgoing client metrics (`httpmetric/`) |
| Unit, loopback HTTP integration and public usage tests | `outcome_test.go`, `outcome_integration_test.go`, `outcome_api_test.go`, `httpmetric/metrics_test.go`, `httpmetric/exchange_test.go` |
| Integration guide for services | `README.md`, «Внедрение» |
| Versions, compatibility, releases, Renovate | `docs/releasing.md`, `CHANGELOG.md`, `.github/workflows/release.yml`, `renovate.json` |
| Independent statements coverage guards and changelog checks | `scripts/` |
| CI, lint | `.github/workflows/ci.yml`, `.github/workflows/private-ci-inputs.yml`, `.finassist-ci.json` (shared source and overrides), `Makefile` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

The minimum Go version is in `go.mod`. The shared Go CI pins the linters and `gorelease`.
A new dependency is named and justified in the PR because importing services inherit it.

## Build in an agent container

- Go: the toolchain from `go.mod` is downloaded by `GOTOOLCHAIN=auto` (the default) on the first `go` command.
- `fin-assist/*` modules come from git, not the proxy: `GOPRIVATE=github.com/fin-assist/*` (set by `Makefile`; export
  it for plain `go` commands).
- Integration tests use loopback HTTP servers. They require permission to bind and connect on loopback.
- `make lint` and `make api` run the pinned tools through `go run`; no separate install.
- The script tests need PyYAML (`python3-yaml`, or `pip install pyyaml`): `scripts/test_workflow_hardening.py` parses
  the workflows with `yaml.safe_load` and fails without it. `scripts/test_lint_policy.py` also builds the pinned
  golangci-lint and downloads the probe's pinned modules (prometheus, otel, x/net, glog, klog, automaxprocs,
  automemlimit; versions in the script or from `go.mod`), so it needs the module proxy.
- Script regressions resolve the pinned shared source with `scripts/common_ci.py`: the initial setup needs GitHub access,
  or an intact prepopulated `.finassist-ci/<revision>` cache. Offline execution also needs the already resolved
  tool/module dependencies listed above; the isolated bootstrap fixtures themselves use local Git after setup.
- `make cover` needs the `covdata` tool, which a toolchain downloaded by `GOTOOLCHAIN` lacks ("no such tool
  covdata"): build it once with `T=$(go env GOTOOLDIR); chmod u+w "$T"; go build -o "$T/covdata" cmd/covdata`.
- Every test or lint run gets a timeout (`timeout 600 make test` or the tool's own): a hung run blocks the session.
- To try the library in a service before a release: `go mod edit -replace github.com/fin-assist/go-<name>=../go-<name>`
  in a local clone of the service. A `replace` never lands in a service PR.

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
- **The service owns the transaction.** A library that writes together with the effect (idempotency, outbox,
  tombstone) takes it through a consumer interface — `interface{ Tx(context.Context) (pgx.Tx, bool) }`, implemented
  by `postgres.DB` of the service template — and returns an error when there is none, instead of writing outside it.
  It never commits or rolls back a transaction it did not open, and calls nothing over the network inside one.
- **Errors**: client-facing errors only through `finerr` constructors; `status.Error`, `status.New`,
  `errdetails.ErrorInfo` are forbidden by the linter; an internal refusal is a bare code built in one function with
  a nolint and its reason. Errors the service handles are exported sentinel values or types, checked with
  `errors.Is` / `errors.As`, and listed in the doc comment.
- Database: SQL with parameters only (`$1`), table and column names are constants; tables are named
  `<library>_<name>` so they never collide with a service's. Migrations follow `docs/migrations.md` of the service
  template; a released migration never changes (`docs/releasing.md`, «Миграции»).
- **SQL construction:** write fixed-structure queries as plain SQL with parameters (`$1`, `$2`, … for
  PostgreSQL). Use [Squirrel](https://github.com/Masterminds/squirrel) (`github.com/Masterminds/squirrel`) only
  when assembling a query dynamically, such as optional predicates or varying column lists. Changing argument
  values alone does not make a query dynamic. This limited use is an approved exception to "standard library
  first". Parameterize values; keep identifiers and structural fragments constant or from an explicit allowlist.
  Use `PlaceholderFormat(sq.Dollar)` for PostgreSQL builders. If a dynamic query cannot be expressed by the
  builder, explain the limitation beside its manual construction and preserve parameterization.
- No validation or logic in the schema (FIN-194, «Что можно в схеме» in the service template's `docs/migrations.md`):
  allowed are `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` with any `ON DELETE` / `ON UPDATE` action (`SET DEFAULT`
  included), `NOT NULL`, `DEFAULT`, indexes (unique, partial and expression ones included) and generated columns
  `GENERATED ALWAYS AS (…) STORED` (a value computed for storage or search, not validation); an identity column
  (`GENERATED ALWAYS AS IDENTITY`) is a separate case, a key, and is allowed too. Not allowed: `CHECK`, `EXCLUDE`,
  triggers, stored functions or procedures, domains with constraints. The library checks such invariants in Go with
  unit tests and runs actions on a write (`pg_notify` included) in the service's transaction. DDL inside a migration
  (a `DO` block creating the initial set of partitions, `RAISE EXCEPTION` in an irreversible down file) runs once on
  `migrate up` / `migrate down`, is not runtime logic and is allowed.
  A cross-row invariant (a former `EXCLUDE`, «one active row», non-overlapping intervals) is expressed by a unique
  index where possible (a partial `UNIQUE`, for example); otherwise code checks it under a lock in the service's
  transaction — `SELECT … FOR UPDATE` of the parent row or a transaction-level advisory lock,
  `pg_advisory_xact_lock(key)` (released on `COMMIT` / `ROLLBACK`; a session `pg_advisory_lock` would stay on the
  pooled connection) — and an integration test with two concurrent writers on PostgreSQL covers it.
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
- **Usage tests — the integration guide works.** Import the library from an external test package as a service would,
  exercise both exported classifiers, and verify the public outcome strings that metrics use. Executable examples
  show the call pattern in the package documentation.

Also:

- A bug fix comes with a test that fails without the fix and reproduces the reported case.
- Security-relevant behaviour (a forged or expired token, a foreign caller, a deleted user, a replayed request,
  hostile input) has negative tests: what must not happen is asserted — the handler did not run, no row was
  written, nothing leaked.
- Concurrent behaviour (two pods, a duplicate request in flight, a crash between steps) is tested for real: two
  connections, two goroutines released together, a transaction rolled back mid-way; no sleeps for synchronisation —
  wait on a channel or a condition with a deadline. Run with `-race`.
- Tests assert behaviour; a test that only executes lines or asserts on a fake it set up itself is not coverage.
- FIN-243 requires independent unit/integration/public API total80 statements gates; see Independent coverage below.
  Coverage percentages do not replace scenario review.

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

CI (table in `README.md`): `go mod tidy` clean, `go vet`, `go test -race` and coverage
of three independent suites, script tests and the `CHANGELOG.md` format, golangci-lint, `gorelease` against the latest tag, and
on PRs the migration checks (existing files unchanged, squawk on new ones). Run `make test` (or `make cover`),
`make lint` and `make api` before pushing.

Workflows: every `actions/checkout` except `release.yml` and `claude.yml` sets `persist-credentials: false`, and a
`run:` script reads branch names and event fields from `env:`, never from `${{ … }}` in its text (FIN-301,
`scripts/test_workflow_hardening.py`, which checks the values decoded by PyYAML in `*.yml` and `*.yaml`).

### Independent coverage (FIN-243)

Unit, integration and public API each require total >=80% Go statements independently, using
pinned go-test-coverage/v2 v2.23.0 and its owner-approved 79.95% rounding. Every suite instruments
the same packages from go list -race ./..., excluding only the exact module/internal/pgtest package
(owner decision 2026-10-25). All tests still run over ./..., including pgtest tests; other ordinary
.go helpers and generated production code remain instrumented.
Combined uses the tool's native comma-profile union and never compensates for a failed level.

Name tests TestUnit..., TestIntegration... or TestAPI... and fuzz targets FuzzUnit...,
FuzzIntegration... or FuzzAPI.... Race-enabled inventory rejects unclassified tests/fuzz targets
before every collector. Executable Example... functions run in API; examples without Output
remain compile-only as in go test. Unit uses no DB/network. Integration uses real dependencies.
API exercises exported Go contracts as a service consumer, including caller-owned PostgreSQL
transactions and actual transport/interceptor chains where applicable; internal fake handlers
are not public API tests. Keep existing examples and all existing tests.

make collect-{unit,integration,api} runs separate race/count1 Go suites with a timeout.
check-suite.sh requires an executed passing Test event and rejects failed/skipped tests and a
missing/empty/corrupt/zero-statement profile. It validates execution evidence, not coverage
percentages. Each make check-... invokes the pinned external analyzer when statements exist. CI=true makes a missing
PostgreSQL dependency an error; ordinary packages with no tests may have package skip events.
The existing required job go checks all six collector/threshold outcomes and fails closed.
Artifacts contain profiles, execution JSONL, native breakdowns/reports and a run summary; fork
PRs use read-only permissions and never write coverage comments. Run make test, make lint and
make api with process timeouts; no UI tests or version tags are part of this change.

Only the exact internal/pgtest package is excluded from all three instrumentation lists.
A similarly named package or a nested package is not excluded. No executable production statements
means the profile guard fails in every library created from this template, even before its module
path is renamed. Current measurements and remaining gaps belong in the PR and docs/testing.md.

FIN-247 (owner decision 2026-10-25): only the original fin-assist/go-library-template may report
N/A for the exact header-only `mode: atomic` profile after a successful, nonempty suite without
skips/failures. GitHub Actions uses GITHUB_REPOSITORY; local runs require the original template's
exact origin URL. Do not rewrite the fixed repository identity in scripts/check-suite.sh when
creating a library; update the new repository's origin instead. Missing, empty or corrupt files
never qualify. The first executable production statement automatically restores the native total80
gate for every level, including zero-hit profiles. Combined is N/A only if all three validated
profiles are N/A; mixed applicability fails. Required go, all suites, lint and migration checks
remain mandatory. Other libraries and go-service-template keep strict gates; no dummy implementation
is added to the template, and N/A is never reported as 100% coverage.

[Go library workflow](../shared.md#go-library-workflow)
[Go library review requests](../shared.md#go-library-review-requests)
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

[Go library checklist](../shared.md#go-library-checklist)

## Renovate automation

FIN-448: the controller requires exactly one App15368 binding for every configured required context
and explicit no-force/no-delete target protection before baseline writes. Conflicting or unknown PR
mergeability blocks retry claims, quarantine and close at entry and final freshness checks; known
nonconflicting blocked red CI may still receive its one retry. Preserve the stricter green merge guards.

FIN-211: dependency-only Renovate PRs may be merged/closed by the reviewed `renovate-policy.yml` controller, after exact-head required CI and bot-only commit checks. Ordinary PRs and release-to-main PRs still require the owner. Do not enable native automerge or bypass protections. Preserve base policy in `renovate-base.json` (schedules, groups, allowed versions and manual Go upgrades); generated target/version approvals live on the separate `renovate-policy` branch. Failed exact values are isolated for explicit Dashboard approval; new values keep their original groups. AndroidX/Compose and mixed groups never auto-merge. See `docs/renovate-policy.md` for credentials, safeguards, bootstrap and verification.

[Go library CI](../shared.md#go-library-ci)

[Renovate configuration](../shared.md#renovate-configuration)
