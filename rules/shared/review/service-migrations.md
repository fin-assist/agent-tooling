- A new migration follows `docs/migrations.md` and passes squawk and up → down → up; it adds no `CHECK`, `EXCLUDE`,
  trigger, stored function or procedure, or domain with constraints (FIN-194; indexes, expression ones included, and
  generated columns are allowed), and the invariant it would have expressed is checked in code with a test.
