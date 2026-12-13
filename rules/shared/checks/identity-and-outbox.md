Run `make test` (or `make cover`), `make lint` and `make api` before pushing. The existing `go` CI job retains
module tidiness, vet, script and changelog checks, then independently collects and checks all three suites.
Each collection/check outcome must succeed. `api` remains the gorelease compatibility check, distinct from API tests.
Existing migration, lint, release and Renovate checks retain their purpose.
