CI (table in `README.md`): `go mod tidy` clean, `go vet`, `go test -race` with PostgreSQL 18 in Docker and three independent statements coverage gates, script tests and the `CHANGELOG.md` format, golangci-lint, `gorelease` against the latest tag, and
on PRs the migration checks (existing files unchanged, squawk on new ones). Run `make test` (or `make cover`),
`make lint` and `make api` before pushing.
