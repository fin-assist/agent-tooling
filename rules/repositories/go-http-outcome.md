# Instructions for code agents

`go-http-outcome` classifies external HTTP failures for «Понятные финансы» ([FIN-576](https://finassist.youtrack.cloud/issue/FIN-576)).
Initial classifier consumers are the Zvonok adapter in `user` and the AI Studio adapter in `assistant`.
Both import a tagged release. The root classifier uses Go’s standard library. The optional httpmetric package (FIN-623) uses Prometheus client_golang for outgoing REST/SSE metrics. There is no database or migration.
This file is read by Claude Code (through `CLAUDE.md`) and Codex. Start with this file and `README.md`.

The dashboard contract in `go-service-template` PR #97 fixes the cross-service metric names `finassist_http_*` and `finassist_sse_*` (FIN-623). These collectors use the cross-service prefixes as an exception to the library-specific prefix rule.

## Keep this file current

[shared/documentation/libraries.md](../shared/documentation/libraries.md)

## Where things are decided

[shared/decisions/library-contracts.md](../shared/decisions/library-contracts.md)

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

[shared/build/go-toolchain.md](../shared/build/go-toolchain.md)
- Integration tests use loopback HTTP servers. They require permission to bind and connect on loopback.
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
[shared/go/library-database.md](../shared/go/library-database.md)
[shared/go/sql-construction.md](../shared/go/sql-construction.md)
[shared/go/validation.md](../shared/go/validation.md)
[shared/go/library-time.md](../shared/go/library-time.md)

## Tests

[shared/tests/library-scope.md](../shared/tests/library-scope.md)
- **Usage tests — the integration guide works.** Import the library from an external test package as a service would,
  exercise both exported classifiers, and verify the public outcome strings that metrics use. Executable examples
  show the call pattern in the package documentation.

Also:

[shared/tests/library-bug-fixes.md](../shared/tests/library-bug-fixes.md)
- FIN-243 requires independent unit/integration/public API total80 statements gates; see Independent coverage below.
  Coverage percentages do not replace scenario review.

## Checks

[shared/checks/api-snapshot.md](../shared/checks/api-snapshot.md)

CI (table in `README.md`): `go mod tidy` clean, `go vet`, `go test -race` and coverage
of three independent suites, script tests and the `CHANGELOG.md` format, golangci-lint, `gorelease` against the latest tag, and
on PRs the migration checks (existing files unchanged, squawk on new ones). Run `make test` (or `make cover`),
`make lint` and `make api` before pushing.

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

[shared/renovate/required-check.md](../shared/renovate/required-check.md)

[shared/renovate/automation.md](../shared/renovate/automation.md)

## Shared Go CI (FIN-372)

[shared/ci/private-inputs.md](../shared/ci/private-inputs.md)

[shared/ci/lint.md](../shared/ci/lint.md)

## Shared Renovate source (FIN-456)

[shared/renovate/source.md](../shared/renovate/source.md)
