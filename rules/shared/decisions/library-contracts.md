- Contracts: `fin-assist/contracts` — `docs/grpc-api.md` (call models, metadata, errors, idempotency, outbox,
  identity), `docs/api.md` (REST), `proto/`. A library that builds client-facing errors imports
  `github.com/fin-assist/contracts/gen/go` (`finerr`) at a tag `gen/go/vX.Y.Z`. A library never defines its own
  `.proto`, error codes or metadata keys: a change goes to `contracts` first (its own FIN issue and PR).
- Architecture: Confluence PF (https://finassist.atlassian.net/wiki/spaces/PF), «Архитектура» («Репозитории и
  структура кода», «Миграции и доступ к БД», and the section of the library's topic). The library's own issue
  (FIN-78, FIN-109, FIN-110, FIN-119, …) holds its scope; versions and releases — `docs/releasing.md` (FIN-118).
- Every change goes through a YouTrack issue (`FIN-<n>`, finassist.youtrack.cloud) referenced in the PR; Renovate
  updates without changes to the library need none (`docs/releasing.md`).
- Mismatches between the contracts, Confluence and this repository are expected. Resolve them in favour of the
  contracts and the owner's latest decision, say so in the PR, and propose (not impose) engineering changes. The
  owner writes backend code himself and is strong in PostgreSQL: schemas and queries are proposed with arguments,
  not decided for him.
