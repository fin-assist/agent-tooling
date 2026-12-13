## Shared Renovate source (FIN-648)

Controller code and regressions follow protected `fin-assist/go-ci/main`. Keep shared Actions refs on
`refs/heads/main`. Local checks use the verified bootstrap. The controller reads consumer configuration
as data and runs only the shared go-ci action in the main-only Environment. Never restore a local
executable controller or run consumer code with its write token.
