<!-- GitHub repository 1424449025 at af4612a01d33289906eff09fb04ec587ae77a90c -->
# Instructions for code agents

The `idempotency` Go library of «Понятные финансы» (B2C personal finance: OFX statement import from T-Bank,
operations, analytics, LLM assistant), FIN-78, made from `fin-assist/go-library-template`. The Go services
(made from `fin-assist/go-service-template`) import it at a tagged version. Read by Claude Code (through
`CLAUDE.md`) and by Codex. This file is the orientation map: read it and `README.md` first, then open only what
the task touches.

[Go library conventions](../shared.md#go-library-conventions)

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
- Database: value/state validation belongs in Go, not CHECK/EXCLUDE, triggers or stored functions; docs/schema.md maps each invariant to its code and tests. SQL with parameters only (`$1`), table and column names are constants; tables are named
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
- The measurable check is independent unit/integration/API coverage: at least 80% statements of the same production package inventory, excluding only the owner-approved internal/pgtest helper. See FIN-243 coverage policy below; meaningful scenarios remain the review criterion.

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

CI (table in `README.md`): `go mod tidy` clean, `go vet`, `go test -race` with PostgreSQL 18 in Docker and three independent statements coverage gates, script tests and the `CHANGELOG.md` format, golangci-lint, `gorelease` against the latest tag, and
on PRs the migration checks (existing files unchanged, squawk on new ones). Run `make test` (or `make cover`),
`make lint` and `make api` before pushing.

Workflows: every `actions/checkout` except `release.yml` and `claude.yml` sets `persist-credentials: false`, and a
`run:` script reads branch names and event fields from `env:`, never from `${{ … }}` in its text (FIN-301,
`scripts/test_workflow_hardening.py`, which checks the values decoded by PyYAML in `*.yml` and `*.yaml`).

### Независимое покрытие statements (FIN-243)

Команды и точная область инструментирования — [docs/testing.md](docs/testing.md).

`make cover-unit`, `make cover-integration` и `make cover-api` независимо требуют **80 % statements** production-кода всех пакетов `./...`, кроме единственного согласованного тестового helper `internal/pgtest`. Unit работает без сети и БД; integration проверяет реальные зависимости; API использует публичный Go API из внешнего тестового пакета и caller-owned PostgreSQL-транзакции. Существующие внутренние usage-тесты остаются integration.

Коллекторы используют одинаковый список `-coverpkg`: штатный `go list -race ./...` перечисляет пакеты, исключается только точное имя `<module>/internal/pgtest`; одноимённые соседние пакеты остаются. Suite по-прежнему запускает `./...`, включая тесты helper. Analyzer не скрывает файлы. Коллекторы используют `-race -count=1 -timeout=8m` и селекторы `TestUnit`/`FuzzUnit`, `TestIntegration`/`FuzzIntegration`, `TestAPI`/`FuzzAPI`; исполняемые `Example` входят в API (обычные примеры без Output только компилируются). `make test-names` проверяет race inventory перед каждым коллектором. JSON execution guard требует реально выполненные успешные Test и отклоняет fail/skip; profile guard отклоняет отсутствующий, пустой, header-only и zero-statement профиль. Обычные пакеты без тестов допустимы. `CI=true` делает недоступную БД ошибкой.

Профили собираются Go из `go.mod`. Только анализатор запускается с `GOTOOLCHAIN=auto`, поскольку требует Go1.27+, даже когда `setup-go` задаёт local; закреплён `go-test-coverage/v2 v2.23.0`; принято его округление **79,95 % → 80,0 %**. `make cover` собирает три профиля и проверяет каждый, `make cover-combined` строит только информационное объединение встроенным comma-profile механизмом инструмента. Низкий уровень нельзя компенсировать combined. Профили `unit.out`, `integration.out`, `api.out`, JSON и штатные отчёты сохраняются как artifacts и в summary. Required check `go` падает при ошибке любого suite/gate; PR-write права и комментарии coverage не нужны.

`make test` сохраняет race-тесты всех уровней, vet, Python-тесты скриптов и CHANGELOG; `make lint`, `make api` и release/migration/Renovate checks сохраняются. Все тестовые запуски ограничиваются временем процесса. БД локально: Docker PostgreSQL18 или `TEST_DATABASE_URL`; пропуск не является успешной проверкой.


[Go library workflow](../shared.md#go-library-workflow)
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
  - Claude is requested only once `.github/workflows/claude.yml` is on `main`: comment-triggered workflows run
    from the default branch. Codex review is independent and is requested when its integration is available.
  - Replies in threads and other comments never mention `@codex` or `@claude`: any mention with text starts them
    again.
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

[Review skill selection](../shared.md#review-skill-selection)

[PostgreSQL review](../shared.md#postgresql-review)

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
- Each suite independently meets total80; remaining uncovered scenarios and any deficit are explained in the PR.

[Renovate for Go projects](../shared.md#renovate-for-go-projects)

[Go library CI](../shared.md#go-library-ci)

[Renovate configuration](../shared.md#renovate-configuration)
