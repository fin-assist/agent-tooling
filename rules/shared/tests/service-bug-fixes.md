- A bug fix comes with a test that fails without the fix and reproduces the reported case, at the lowest level that
  shows it, plus an API test when the caller saw the bug.
- Security-relevant behaviour (foreign caller, another user's object, deleted user, consent gates, hostile input)
  has negative tests: what must not happen is asserted — the handler did not run, no row was written, nothing leaked.
- Tests assert behaviour; a test that only executes lines or asserts on a fake it set up itself is not coverage.
  Run with `-race`; no sleeps for synchronisation — wait on a channel or a condition with a deadline.
