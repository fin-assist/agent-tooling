FIN-524: `shared-remote-ci.yml@main` sends same-repository PR and main push identities to the private infra broker.
Keep the required go, lint, image and PR migrations gates and verify the current run attempt at each gate.
For same-repository PRs and main pushes, the trusted relay uses GO_MODULES_TOKEN only to check out the resolved
go-ci source, and CI_BROKER_TOKEN (existing RENOVATE_POLICY_TOKEN) to dispatch and poll infra. It never checks
out service code. Private dependencies are prepared in infra; execution runners receive no cross-repository credentials. Source CI publishes no
private cache, coverage or image artifacts. Re-run all jobs when retrying an incomplete relay attempt.
Add new private dependency repositories to the reviewed infra allowlist before changing Go manifests.
To repeat a run locally, set `FINASSIST_CI_REVISION` to its reported go-ci SHA.
