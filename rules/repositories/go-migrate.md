<!-- GitHub repository 1432968201 at f6338a78474c5028c606f30df44fff24ce5457ca -->
# Instructions for code agents

`fin-assist/go-migrate` (FIN-251 / FIN-248) is the shared PostgreSQL migration runner,
extracted from the service template. The root `migrate` package owns dedicated migration
connections, ordered sources and separate version tables. Public `migratetest` accepts an
explicit admin DSN / caller-owned empty database; it never reads environment or starts
containers. Services adopt the tagged library in their own PRs. Read `README.md` first.

[Go library conventions](../shared.md#go-library-conventions)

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

### Stack

Versions are in `go.mod` (Go toolchain included), the pinned shared source `common/versions.json` (linters)
and `Makefile` (local gorelease, required to match the pinned `shared-api.yml` in CI), `internal/pgtest.DefaultImage` (PostgreSQL). The same pieces as the services where needed: pgx v5,
golang-migrate, grpc-go, protobuf, prometheus client_golang, testcontainers-go, squawk. A new dependency is named in
the PR with why it is needed: every service that imports the library inherits it.

## Build in an agent container

- Go: the toolchain from `go.mod` is downloaded by `GOTOOLCHAIN=auto` (the default) on the first `go` command.
- `fin-assist/*` modules come from git, not the proxy: `GOPRIVATE=github.com/fin-assist/*` (set by `Makefile`; export
  it for plain `go` commands).
- Docker is usually absent in an agent container, so testcontainers cannot start PostgreSQL. Run a local server and
  point the tests at it: `TEST_DATABASE_URL='postgres://postgres@localhost:<port>/postgres?sslmode=disable' make test`.
  Without either, integration tests are skipped locally and fail in CI (`CI` set) — a skip is not a pass.
- `make lint` and `make api` run the pinned tools through `go run`; no separate install.
- Script checks first resolve the pinned shared source from GitHub unless its verified cache is already warm.
  A fresh environment needs GitHub access as well as the Go module proxy; cached source alone does not cache Go tools.
- The script tests need PyYAML (`python3-yaml`, or `pip install pyyaml`): `scripts/test_workflow_hardening.py` parses
  the workflows with `yaml.safe_load` and fails without it. `scripts/test_lint_policy.py` also builds the pinned
  golangci-lint and downloads the probe's pinned modules (prometheus, otel, x/net, glog, klog, automaxprocs,
  automemlimit; versions in the script or from `go.mod`), so it needs the module proxy.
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

[Go library tests](../shared.md#go-library-tests)

[Go library checks](../shared.md#go-library-checks)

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

- Branches: `<kind>/<slug>` — `feature/…`, `fix/…`, `tooling/…`; a PR targets `main`. Renovate's `renovate/…`
  branches are the exception. Commits: imperative English subject (`Add …`, `Fix …`, `Address review: …`).
- PR title and description in Russian: what changed and why, the `CHANGELOG.md` line, whether the change is
  incompatible (`docs/releasing.md`) and what services must do, deviations from the contracts or docs, how it was
  checked. A PR for a single issue starts its title with the key (`FIN-109 Доставщик outbox`); a PR for several
  issues lists all of them in the description, each linked (`https://finassist.youtrack.cloud/issue/FIN-<n>`).
- A dependency on a contract change: the contract PR is merged and `gen/go` tagged first, then the library PR bumps
  the module.
- Releases follow `docs/releasing.md`: an agent may open the release PR on the owner's command; the owner merges it
  and pushes the tag. An agent never pushes, moves or deletes a tag.

[Local tests and reviewers](../shared.md#local-tests-and-reviewers)

[Go library review requests](../shared.md#go-library-review-requests)
[Review follow-up](../shared.md#review-follow-up)

## Code Review Rules

Apply the [shared review policy](../AGENTS.md) and all linked sections of this profile.

[Review skill selection](../shared.md#review-skill-selection)

[Mandatory review safeguards](../shared.md#mandatory-review-safeguards)

[Go constants in review](../shared.md#go-constants-in-review)

### Existing mandatory review passes

Both reviewers apply `Code Review Rules`. Three areas get a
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

[Renovate for Go projects](../shared.md#renovate-for-go-projects)

[Go library CI](../shared.md#go-library-ci)


[Renovate configuration](../shared.md#renovate-configuration)
