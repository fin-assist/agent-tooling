Controller code and regressions live in protected `fin-assist/go-ci/main`; see `docs/renovate-policy.md`.
Keep the manifest and both workflow action pins equal. Local checks delegate through the unchanged
verified bootstrap; never restore a local executable controller or run consumer code with its write token.
