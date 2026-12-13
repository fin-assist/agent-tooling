CI (table in `README.md`): `go mod tidy` clean, `go vet`, `go test -race` with PostgreSQL 18 in Docker and three independent statements coverage gates,
golangci-lint, image build, and on PRs the migration checks (existing files unchanged, squawk on new ones). Run
`make test` (or `make cover`) and `make lint` before pushing.
