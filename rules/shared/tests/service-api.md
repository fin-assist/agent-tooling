- **API tests — all new functionality.** Every new or changed RPC is tested through the service's API as a caller
  sees it: `apitest.Start(t)` runs the whole assembly (`internal/app`: interceptors, access table, handlers,
  PostgreSQL with migrations) and the test calls it with the generated client as `bank-bff` (`apitest.User`) or
  another service (`apitest.Caller`). Assert the status code, `ErrorInfo.reason` (`apitest.Reason`) and metadata, and
  the response fields against the contract — not the message text. Cover the main path, every error the contract
  lists for the method, a foreign caller, another user's object and a deleted user.
- **API tests in `bank-bff` — every REST endpoint.** `bank-bff` is covered by API tests too, at its own API — the
  REST of `openapi.yaml` the mobile client calls: a real HTTP request to the `bank-bff` handler (`httptest`), the
  services behind it played by fake gRPC servers on bufconn that answer with success and with each registry error.
  Every response is validated against `openapi.yaml` (kin-openapi), and the test asserts the HTTP status,
  `error.code`, `details[]`, headers (`Retry-After`, `Idempotency-Key` handling) and SSE events — the main path, every
  error `docs/api.md` lists for the endpoint (including the translation of each `reason` by `finerr.ToREST` and an
  unknown one into 500), a missing or bad token, a missing `Idempotency-Key`, a body that fails the schema, an
  unsupported client version. Every operation of `openapi.yaml` that `bank-bff` serves has at least one API test.
