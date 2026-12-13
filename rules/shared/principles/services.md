- **No frameworks.** No web or RPC frameworks (gin, echo, fiber, go-kit), no ORM (gorm, ent), no DI containers or
  generators (fx, wire, dig), no config frameworks (viper): the standard library, grpc-go and explicit wiring in
  `internal/app`. `depguard` in `.finassist-ci/generated/.golangci.yml` rejects the common ones.
- **Standard library first.** Use `net/http`, `log/slog`, `encoding/json`, `errors`, `testing`, `context`,
  `database/sql` interfaces and the rest of the standard library wherever they do the job; tests use `testing` (no
  testify, gomock). A third-party package only where the standard library has no equivalent — the PostgreSQL driver
  (pgx), gRPC and protobuf, protovalidate, golang-migrate, the Prometheus client, testcontainers — and a new one is
  named in the PR with why the standard library is not enough.
- **SOLID, the Go way:**
  - single responsibility — a package and a type have one reason to change: a usecase does not format messages, a
    handler does not hold business rules, a repository does not decide;
  - open/closed — new behaviour is a new type behind an existing interface (a repository, a client, a job), not a
    flag or a type switch in old code;
  - Liskov — every implementation of an interface keeps its contract, fakes in tests included: the same errors for
    the same cases, no panics where the real one returns an error;
  - interface segregation — small interfaces declared by the consumer with only the methods it calls;
  - dependency inversion — usecases depend on those interfaces, never on adapters; `wire()` passes the
    implementations in.
