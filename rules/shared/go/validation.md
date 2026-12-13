- No validation or logic in the schema (FIN-194, «Что можно в схеме» in the service template's `docs/migrations.md`):
  allowed are `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` with any `ON DELETE` / `ON UPDATE` action (`SET DEFAULT`
  included), `NOT NULL`, `DEFAULT`, indexes (unique, partial and expression ones included) and generated columns
  `GENERATED ALWAYS AS (…) STORED` (a value computed for storage or search, not validation); an identity column
  (`GENERATED ALWAYS AS IDENTITY`) is a separate case, a key, and is allowed too. Not allowed: `CHECK`, `EXCLUDE`,
  triggers, stored functions or procedures, domains with constraints. The library checks such invariants in Go with
  unit tests and runs actions on a write (`pg_notify` included) in the service's transaction. DDL inside a migration
  (a `DO` block creating the initial set of partitions, `RAISE EXCEPTION` in an irreversible down file) runs once on
  `migrate up` / `migrate down`, is not runtime logic and is allowed.
  A cross-row invariant (a former `EXCLUDE`, «one active row», non-overlapping intervals) is expressed by a unique
  index where possible (a partial `UNIQUE`, for example); otherwise code checks it under a lock in the service's
  transaction — `SELECT … FOR UPDATE` of the parent row or a transaction-level advisory lock,
  `pg_advisory_xact_lock(key)` (released on `COMMIT` / `ROLLBACK`; a session `pg_advisory_lock` would stay on the
  pooled connection) — and an integration test with two concurrent writers on PostgreSQL covers it.
