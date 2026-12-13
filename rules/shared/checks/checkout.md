Workflows: every `actions/checkout` except `release.yml` and `claude.yml` sets `persist-credentials: false`, and a
`run:` script reads branch names and event fields from `env:`, never from `${{ … }}` in its text (FIN-301,
`scripts/test_workflow_hardening.py`, which checks the values decoded by PyYAML in `*.yml` and `*.yaml`).
