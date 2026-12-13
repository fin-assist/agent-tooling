The criterion is not a percentage of lines but whether the use cases of the changed functionality are covered; the
80 % target is the author's minimum. For each behaviour the PR adds or changes:

1. List its use cases from the code, the contract and the issue: the main path; alternative paths; every error a
   service can get back (missing transaction, conflict, timeout, a database error, a cancelled context); boundary
   values; repeated and concurrent calls (a retry with the same key, two pods at once, a crash between steps); a
   deleted user; a newer or older peer.
2. Map each case to the test that covers it and check the three levels of Tests above: new code without a unit test,
   new functionality without an integration test, or an entry point without a usage test is a finding.
3. Post a finding for an uncovered case only when it is reachable in the changed code and its behaviour is added or
   changed by the PR; name the concrete case and the layer that should cover it.

Also check that a test would fail if its case broke, that every migration passes up → down → up, and that
security-relevant behaviour has negative tests.
