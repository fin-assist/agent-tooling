Every service pins a version and updates through a Renovate PR (`docs/releasing.md`). For each changed exported
identifier, behaviour, migration and dependency check:

- Whether it is incompatible by «Что считается несовместимым» in `docs/releasing.md` (the `api` job's gorelease
  report helps for the Go API, not for behaviour). An incompatible change says so in the PR and in `CHANGELOG.md`
  under «Несовместимо» with what a service must change; from `v1` on it needs a new major path instead.
- A released migration file is never edited; a schema change a service depends on goes in two releases.
- Defaults, error codes, metric names and labels keep their meaning; a new option defaults to the old behaviour.
- A new exported identifier is needed by a service now, not "for later": the surface only grows.
- The minimum Go version and the `contracts/gen/go` version are not raised without a reason in the PR.
