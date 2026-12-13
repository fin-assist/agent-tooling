# Instructions for code agents

go-postgres is the shared PostgreSQL transaction manager and constraint-error infrastructure of
«Понятные финансы» (FIN-195). Services select transaction boundaries; adapters supply operation-specific
error mappers. FIN-253 adds explicit ownership of pools created by OpenPools; New(pool) still
borrows caller-owned pools. The library contains no domain-to-contract mapping and owns no tables or migrations.
It is based on go-library-template. Read README.md before changing the public API.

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
| Transaction API and error mapping | `manager.go`, `errors.go` (no migrations) |
| Opt-in named statement metrics and per-physical-pool connection gauges | `metrics.go`; exported names and lifecycle in README «Метрики PostgreSQL для Grafana» |
| Optional owned primary/replica pool lifecycle | `pools.go`; routing remains in service adapters |
| PostgreSQL for tests, up → down → up check | `internal/pgtest/`: only server selection; databases, file rules and the walk delegate to the tagged `go-migrate` (`migratetest`, `migrate.Validate`; FIN-320) |
| Integration guide for services | `README.md`, «Внедрение» |
| Versions, compatibility, releases, Renovate | `docs/releasing.md`, `CHANGELOG.md`, `.github/workflows/release.yml`, `renovate.json` |
| Independent statements coverage guards and changelog checks | `scripts/` |
| CI, lint | `.github/workflows/ci.yml`, `.github/workflows/private-ci-inputs.yml`, `.finassist-ci.json` (shared source and overrides), `Makefile` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

Versions are in `go.mod` (Go toolchain included), the pinned shared source `common/versions.json` (linters)
and `Makefile` / pinned `shared-api.yml` (matching gorelease pins), `internal/pgtest.DefaultImage` (PostgreSQL), `go-migrate` (test-only, FIN-320). The same pieces as the services where needed: pgx v5,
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
- Every library PR adds a Russian entry to `CHANGELOG.md` under `[Unreleased]` in that same PR, including
  documentation, tests and CI changes. Include its FIN key when there is one; internal changes must not claim a
  runtime or API change. A release PR moves the accumulated entries into the version section (`docs/releasing.md`).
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
  `scripts/test_lint_policy.py` runs the pinned shared linter (`common/versions.json` at the manifest SHA) on a hermetic probe
  module, for linux and windows: every forbidden and allowed form, chains such as
  `prometheus.DefaultRegisterer.MustRegister(c)` or `log.Default().Printf` and an aliased import are reported by their
  first identifier. The probe's versions follow one rule (`expected_pin`): a module in `go.mod` gets max(`go.mod`, its
  hand pin) exactly; a module absent from `go.mod` gets its hand pin (`HAND_PINS`, only for modules the probe imports),
  which tidy may raise but never lower; `FROM_GO_MOD` modules follow `go.mod` exactly. Renovate does not read hand pins.
- **The service selects transaction boundaries.** go-postgres opens and completes only the transaction
  it creates for an outer Run; nested Run joins it. An unfinished transaction is rolled back on error,
  panic or runtime.Goexit, even after request cancellation. RunMapped accepts one mapper for the entire outer
  operation, never a global or per-statement registry. Other libraries obey: A library that writes together with the effect (idempotency, outbox,
  tombstone) takes it through a consumer interface — `interface{ Tx(context.Context) (pgx.Tx, bool) }`, implemented
  by `postgres.DB` of the service template — and returns an error when there is none, instead of writing outside it.
  It never commits or rolls back a transaction it did not open, and calls nothing over the network inside one.
- **Pool ownership:** New(pool) never acquires ownership of a supplied pool. OpenPools creates and owns its
  primary/replica pair, closing all partial startup resources and each pool once on Close. Stop users and return
  acquired connections before Close. Keep explicit service-side read routing and operation mapping; do not import
  service or gRPC context packages. Connection errors expose only documented safe causes, never raw DSN/driver text.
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

make collect-{unit,integration,api} runs separate race/count1 Go suites with a timeout.
check-suite.sh requires an executed passing Test event, rejects failed/skipped tests and a
missing/empty/header-only/zero-statement profile. It validates execution evidence, not coverage
percentages. Each make check-... invokes the pinned external analyzer. CI=true makes a missing
PostgreSQL dependency an error; ordinary packages with no tests may have package skip events.
The existing required job go checks all six collector/threshold outcomes and fails closed.
Artifacts contain profiles, execution JSONL, native breakdowns/reports and a run summary; fork
PRs use read-only permissions and never write coverage comments. Run make test, make lint and
make api with process timeouts; no UI tests or version tags are part of this change.

A scaffold with no executable public implementation or a deficit is an unmet criterion, not a
passing empty library. Current measurements and remaining gaps belong in the PR and docs/testing.md.
Only the exact internal/pgtest package is excluded from all three instrumentation lists.
A similarly named package or a nested package is not excluded. No executable production statements
means the existing profile guard fails; an empty scaffold never passes as 100%.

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
- Check that the PR references its YouTrack issue, adds its `CHANGELOG.md` line (including docs/test/CI-only PRs),
  and updates `README.md` («Внедрение»), this file and `docs/` when it changes what they describe.

### Security

[shared/review/library-security.md](../shared/review/library-security.md)
- New dependencies: flag a new library that gets network, storage or data access, so the owner decides on it.

### Tests

[shared/review/library-tests.md](../shared/review/library-tests.md)

### Compatibility

[shared/review/library-compatibility.md](../shared/review/library-compatibility.md)

### Checklist

- New code has unit tests; new functionality has integration tests; entry points have usage tests and examples.
- Every PR has a `CHANGELOG.md` line; incompatible changes go under «Несовместимо», and the PR says so.
- A new client-facing error goes through `finerr`; a new reason or metadata key exists in `contracts` first.
- A new query by a key is scoped by its owner and has a test with another owner's key.
- A write that goes with an effect uses the service's transaction and fails without one.
[shared/review/library-migrations.md](../shared/review/library-migrations.md)
- A new metric is `finassist_<library>_…` with bounded labels and is listed in the README.
- No logger, registry, clock or setting is taken from process-wide state.
- Each suite independently meets its total80 statements gate; unmet scenarios and coverage remain explicit.

## Renovate automation

[shared/renovate/required-check.md](../shared/renovate/required-check.md)

[shared/renovate/automation.md](../shared/renovate/automation.md)

FIN-237: unless repository variable `RENOVATE_POLICY_ENABLED` is exactly `true`, the controller is a successful no-op: no credentials, config sync or API requests. A separate workflow gate with no permissions, secrets or environment compares the value case-sensitively in shell and emits only literal true/false; the privileged job needs that output before entering its environment. Do not compare the raw variable with Actions `==`, which ignores case. `--bootstrap` is an explicit separate operation that always requires `RENOVATE_POLICY_TOKEN`, even while disabled. Bootstrap and protect the repository's own `renovate-policy` presets before merging a config that references them; activation follows verified credentials, main-only environment and strict branch protections. Never replace a missing policy token with `GITHUB_TOKEN`.

## Shared Go CI (FIN-372)

[shared/ci/private-inputs.md](../shared/ci/private-inputs.md)

[shared/ci/lint.md](../shared/ci/lint.md)

## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)
