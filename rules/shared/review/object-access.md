- A new query by object ID is scoped by the user and has a test with another user's ID.
- A new effect with an idempotency record or an outbox row is written in one `db.Run`, and a retry test shows it is
  not applied twice.
