# Instructions for code agents

`go-worker` supervises cooperative background jobs for «Понятные финансы» (FIN-252, epic FIN-248).
Extracted from go-service-template internal/worker; consumers adopt it in separate service tasks.
Read README.md before changing the public lifecycle/clock contract. No database, RPC, migrations or service jobs
belong in this module. Bank-bff is outside this extraction.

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
| Cooperative supervision, scheduling and injected dependencies | `worker.go`, `clock.go` |
| Deterministic clock tests; real lifecycle tests; external consumer API | `worker_unit_test.go`, `lifecycle_test.go`, `consumer_api_test.go` |
| Integration guide for services | `README.md`, «Внедрение» |
| Versions, compatibility, releases, Renovate | `docs/releasing.md`, `CHANGELOG.md`, `.github/workflows/release.yml`, `renovate.json` |
| Independent statements coverage guards and changelog checks | `scripts/` |
| CI, lint | `.github/workflows/ci.yml`, `.github/workflows/private-ci-inputs.yml`, `.finassist-ci.json` (shared source and overrides), `Makefile` |
| PR review by Claude | `.github/workflows/claude.yml` |

### Stack

Go standard library only. Go/compiler and analyzer versions remain in go.mod/Makefile; linter versions come from the pinned shared source common/versions.json, and the gorelease pins in Makefile and the pinned shared-api.yml must match.
The module has no PostgreSQL helper or SQL. Existing Python CI/release/coverage regressions remain mandatory.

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
[shared/go/identity-and-worker.md](../shared/go/identity-and-worker.md)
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

## go-worker lifecycle contract (FIN-252)

- Explicit caller-owned Logger, Clock and restart delay; zero delay preserves five seconds. No mutable RestartDelay.
- Run validates the whole batch before starting goroutines, joins all cooperative cleanup and returns ctx.Err().
- Every first iteration is immediate; ticker starts before it, errors continue on schedule, panics restart via Run.
- Job names are bounded operator configuration. Log fixed reasons only, never arbitrary job errors/panic payloads.
- Clock ports are for deterministic scheduling tests, not generic factories or runtime registries. SystemClock is stdlib.
- No service business jobs/distributed locks are implemented here. Services own idempotency and cross-pod coordination.
- This repository is strictly subject to all three total80 gates. Fixed original-template identity in check-suite.sh stays unchanged.
- No merge, tags or controller changes.

## Renovate early-off contract (FIN-260)

- Only exact lowercase true admits the privileged controller job. Keep the independent gate free of secrets, Environment and checkout, with empty permissions.
- Disabled ordinary CLI returns before credentials, files or API; explicit bootstrap remains credential-required and never activates automation.
- Own preset bootstrap/protection is an owner operation before runtime merge. Activation requires a separate owner command; do not modify controller settings in this PR.

## Shared Go CI (FIN-372)

[shared/ci/private-inputs.md](../shared/ci/private-inputs.md)

[shared/ci/lint.md](../shared/ci/lint.md)


## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)
