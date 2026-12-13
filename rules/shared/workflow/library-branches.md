- Branches: `<kind>/<slug>` — `feature/…`, `fix/…`, `tooling/…`; a PR targets `main`. Renovate's `renovate/…`
  branches are the exception. Commits: imperative English subject (`Add …`, `Fix …`, `Address review: …`).
- PR title and description in Russian: what changed and why, the `CHANGELOG.md` line, whether the change is
  incompatible (`docs/releasing.md`) and what services must do, deviations from the contracts or docs, how it was
  checked. A PR for a single issue starts its title with the key (`FIN-109 Доставщик outbox`); a PR for several
  issues lists all of them in the description, each linked (`https://finassist.youtrack.cloud/issue/FIN-<n>`).
- A dependency on a contract change: the contract PR is merged and `gen/go` tagged first, then the library PR bumps
  the module.
- Releases follow `docs/releasing.md`: an agent may open the release PR on the owner's command; the owner merges it
  and pushes the tag. An agent never pushes, moves or deletes a tag.
