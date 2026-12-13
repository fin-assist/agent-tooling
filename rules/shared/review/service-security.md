The service handles a user's bank operations, phone number, statement files and assistant dialogue (personal data
under 152-ФЗ). A finding names what leaks or breaks and how a client, another user or a compromised service gets to
it. Check:

- Object access: every query by an object ID is scoped by the user (`WHERE user_id = $n` with the user from
  `reqctx.UserID` or the system call's `user_id`); another user's object gives `NOT_FOUND`, not its data or a
  different error that confirms it exists (IDOR / BOLA).
- Identity: the user never comes from a request field in a user call; a new method has its row in `AccessPolicy()`
  matching grpc-api.md 3.3 (callers and model); hints `x-client-ip`, `x-client-version`, `x-read-primary` are used
  only as the server package sets them; `x-client-version` never decides access or limits.
- Errors: client-facing errors only through `finerr`; `status.message`, `error` details and logs contain no SQL,
  stack traces, tokens, DSNs or other users' data; an internal refusal is a bare code.
