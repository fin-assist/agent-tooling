Versions are in `go.mod` (Go toolchain included), `.github/workflows/ci.yml` and `common/versions.json` in the pinned shared CI source (golangci-lint), `compose.yaml`
and `internal/testdb.DefaultImage` (PostgreSQL). Main pieces: grpc-go, protobuf, protovalidate, pgx v5, golang-migrate,
prometheus client_golang, testcontainers-go, squawk; the fin-assist libraries above. A new dependency is named in
the PR with why it is needed.
