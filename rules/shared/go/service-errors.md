- Errors to callers: only `finerr` constructors (`finerr.NotFound()`, `finerr.LimitExceeded(resetsAt)`).
  `status.Error`, `status.New`, `errdetails.ErrorInfo` are forbidden by the linter; an internal refusal is a bare
  code through `bare()` in the server package. A new client reaction needs a new code in `contracts` first. A
  handler may return a `finerr` error wrapped with `%w` or any other error: the interceptor sends the caller the
  unwrapped status or a bare `INTERNAL` (`CANCELLED` / `DEADLINE_EXCEEDED` for context errors) and logs the
  original, so no text of a wrapped error leaves the process (the tagged `go-grpc/server` contract linked from `docs/server.md`).
