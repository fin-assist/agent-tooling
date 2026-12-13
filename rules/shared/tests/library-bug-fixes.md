- A bug fix comes with a test that fails without the fix and reproduces the reported case.
- Security-relevant behaviour (a forged or expired token, a foreign caller, a deleted user, a replayed request,
  hostile input) has negative tests: what must not happen is asserted — the handler did not run, no row was
  written, nothing leaked.
- Concurrent behaviour (two pods, a duplicate request in flight, a crash between steps) is tested for real: two
  connections, two goroutines released together, a transaction rolled back mid-way; no sleeps for synchronisation —
  wait on a channel or a condition with a deadline. Run with `-race`.
- Tests assert behaviour; a test that only executes lines or asserts on a fake it set up itself is not coverage.
