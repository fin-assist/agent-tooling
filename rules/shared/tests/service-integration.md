- **Integration tests — all new functionality.** Every new or changed behaviour is tested against its real
  dependencies: repositories, migrations, transactions and locks against PostgreSQL (`testdb.DSN`), not mocks of
  pgx — the SQL itself is what is tested; clients of other services against a fake gRPC server on bufconn
  (retries, deadlines, metadata); jobs and the outbox through a real run. Every migration passes up → down → up
  (`migrations/migrations_test.go`).
