The services handle a user's bank operations, phone number, statement files and assistant dialogue (personal data
under 152-ФЗ); a library sits on their trust boundaries. A finding names what leaks or breaks and how a client,
another user or a compromised service gets to it. Check:

- Identity: a user comes only from a verified token (`sub`), a caller only from a verified service token; signature,
  algorithm (no `none`, no switch to a symmetric one), `exp`, `iss`, `aud` are checked; unknown key IDs refresh keys
  with a rate limit; a missing rule denies.
- Object access: every query by a key is scoped by its owner (`user_id`, scope, endpoint); another user's record is
  never returned or overwritten.
- Errors: client-facing errors only through `finerr`; error texts, details and logs contain no SQL, stack traces,
  tokens, keys, DSNs or other users' data; `PERMISSION_DENIED` to a foreign caller carries no details.
- Secrets: tokens, keys and DSNs never in logs, metric labels or error texts; stored secrets (an idempotent response
  of a token refresh) are encrypted and kept no longer than the contract says.
- SQL: parameters only; nothing from a caller selects a table, column, `ORDER BY` fragment or file path.
- Transactions: the record and the effect are written in the service's transaction; no write outside it, no network
  call inside it; a deleted user's data is not written back.
- Untrusted input: sizes, counts, lengths and nesting are bounded; a hostile value ends in a handled error, not a
  panic, a hang or memory growth.
- Process-wide state: no global logger, registry, environment or mutable package variable that one service's
  setting could leak into another code path.
- Dev hooks: a dev-only constructor cannot be reached by configuration in `stage` or `prod`.
