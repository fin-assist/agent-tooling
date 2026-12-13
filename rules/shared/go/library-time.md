- Time: "now" comes from the injected clock, never `time.Now()` in logic or queries; durations for metrics and
  timeouts may use `time.Now()` / `time.Since`. Money: integer minor units (`int64`), never floats.
- Concurrency: an exported type says whether it is safe for concurrent use; a background goroutine is started only
  by a `Run(ctx)` the service calls (a `worker.Job`), stops when the context ends and never outlives it.
- Logs: `*Context` methods of the passed logger; no tokens, keys, DSNs, statement contents or assistant dialogue in
  logs or errors. Metrics: names `finassist_<library>_…`, help texts, bounded labels only — never `user_id`, an
  object ID or free text; the README lists them.
- Dev-only behaviour (a dev token source, a fake verifier) is a separate constructor the service can call only in
  `ENV=dev`, and the library documents that; it never switches on by itself.
