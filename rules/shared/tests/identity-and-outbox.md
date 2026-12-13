- FIN-243 requires at least 80% of Go statements independently in unit, integration and consumer API suites.
  All three derive the same `-coverpkg` list from `go list -race ./...`, excluding only the exact package
  `<module>/internal/pgtest` by the owner's FIN-243 decision. Nested and similarly named packages remain included.
  Tests still run against `./...`, including the harness tests. An empty instrumentation list fails collection.
  No analyzer-only exclusions or other package/file exclusions are allowed.
  `go-test-coverage/v2` v2.23.0 enforces total80; its rounding accepts 79.95% as 80.0%.
  Combined coverage is an informational union, never a substitute for any individual gate.
- Name tests/fuzz targets `TestUnit...`/`FuzzUnit...`, `TestIntegration...`/`FuzzIntegration...` or
  `TestAPI...`/`FuzzAPI...`. Executable public Go examples belong to API. A race-enabled inventory runs before
  every collection and rejects unclassified tests. Existing compile-only examples remain compile-only.
- Unit tests have no database or network. Integration exercises real dependencies. API tests exercise public Go
  entry points as a service consumer; stateful API tests use real PostgreSQL in caller-owned transactions.
- Empty suites, skipped or failed actual tests, and missing/empty/header-only profiles fail. Missing PostgreSQL
  fails in CI. The small JSON/grep guard validates execution and profile inputs; it calculates no coverage.
