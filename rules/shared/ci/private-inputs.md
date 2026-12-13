The trusted `private-ci-inputs.yml` listens for an in-progress PR CI run and
uses the protected `go-ci/main` workflow. It validates the same-repository PR,
target branch and selected go-ci SHA before preparing an artifact. PR checks
verify the manifest checksums and use that artifact without `GO_MODULES_TOKEN`.
To repeat a run locally, set `FINASSIST_CI_REVISION` to its reported SHA.
