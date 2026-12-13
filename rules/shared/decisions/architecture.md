- Architecture, MVP scope, product decisions: Confluence PF (https://finassist.atlassian.net/wiki/spaces/PF),
  «Архитектура» (including «Миграции и доступ к БД» and «Репозитории и структура кода»). When the docs here and the
  contracts differ, the contracts and the owner's latest decision win; say so in the PR.
- Every change goes through a YouTrack issue (`FIN-<n>`, finassist.youtrack.cloud) referenced in the PR.
- Mismatches between the contracts, Confluence and this repository are expected. Resolve them in favour of the
  contracts and the owner's latest decision, say so in the PR, and propose (not impose) engineering changes; keep them
  non-radical. The owner writes backend code himself and is strong in PostgreSQL: schemas and queries are proposed
  with arguments, not decided for him.
