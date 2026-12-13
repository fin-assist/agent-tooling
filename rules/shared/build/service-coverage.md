- `make cover` (or `go test -coverpkg=./... -coverprofile=cover.out ./...`) needs the `covdata` tool, which a
  toolchain downloaded by `GOTOOLCHAIN` lacks ("no such tool covdata"): build it once with
  `T=$(go env GOTOOLDIR); chmod u+w "$T"; go build -o "$T/covdata" cmd/covdata`.
- The image needs Docker; without it say in the PR that the image was built only by the CI job `image`.
