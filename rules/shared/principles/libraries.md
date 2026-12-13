- **No frameworks**, **standard library first**, **SOLID the Go way** — as in the services; `depguard` rejects the
  common frameworks, ORMs, DI containers, third-party loggers, testify and gomock.
- **A library is a dependency of five services.** Its exported API is a contract: small, documented, hard to misuse.
  Prefer a few functions and option structs over a wide surface; every exported identifier is a promise kept until
  the next major version (`docs/releasing.md`).
