### Independent coverage (FIN-243)

Unit, integration and public API each require total >=80% Go statements independently, using
pinned go-test-coverage/v2 v2.23.0 and its owner-approved 79.95% rounding. Every suite instruments
the same packages from go list -race ./..., excluding only the exact module/internal/pgtest package
(owner decision 2026-10-25). All tests still run over ./..., including pgtest tests; other ordinary
.go helpers and generated production code remain instrumented.
Combined uses the tool's native comma-profile union and never compensates for a failed level.

Name tests TestUnit..., TestIntegration... or TestAPI... and fuzz targets FuzzUnit...,
FuzzIntegration... or FuzzAPI.... Race-enabled inventory rejects unclassified tests/fuzz targets
before every collector. Executable Example... functions run in API; examples without Output
remain compile-only as in go test. Unit uses no DB/network. Integration uses real dependencies.
API exercises exported Go contracts as a service consumer, including caller-owned PostgreSQL
transactions and actual transport/interceptor chains where applicable; internal fake handlers
are not public API tests. Keep existing examples and all existing tests.
