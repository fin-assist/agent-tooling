- A new migration follows the service template's `docs/migrations.md`, passes squawk and up → down → up, and no
  existing file changed; it adds no `CHECK`, `EXCLUDE`, trigger, stored function or procedure, or domain with
  constraints (FIN-194; indexes, expression ones included, and generated columns are allowed).
