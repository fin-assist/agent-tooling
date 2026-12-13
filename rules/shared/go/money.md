- Money: integer minor units (`int64`, `_minor`), never floats; the sign follows the contract.
- Tolerance of what the service does not know yet: an enum value of another service it does not know (newer
  producer) follows the rule of that field in grpc-api.md 8 — hide the field or fail the call with an alert — never
  a panic or a silent default that changes meaning; an unknown field is ignored (protobuf does it). A new enum
  value or error metadata key follows the rollout order of grpc-api.md 5.1 and 8.
- Dev-only hooks — `AUTH_MODE=insecure-dev`, dev verifiers and tokens, reflection, test helpers — stay unreachable
  outside `ENV=dev`: config rejects them, and code must not add another way around it.
- Logs: `slog` `*Context` methods; no tokens, DSNs, statement contents or assistant dialogue in logs or errors.
  The debug log of a request masks `token` fields and clears every `bytes` field; other personal data in a
  request is logged at `debug` as is. Metric labels: bounded values only — never `user_id`, an operation ID or
  free text.
- Document in moderation: a doc comment on exported identifiers of packages others use, comments where the logic is
  not obvious (accounting rules, idempotency, locks, transaction boundaries), not on every function.
