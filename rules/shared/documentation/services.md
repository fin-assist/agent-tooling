A PR that changes what this file, `README.md` or `docs/` say (layout, commands, CI checks, conventions, process)
updates them in the same PR. A service made from the template rewrites the first paragraph for itself.
- Blocks between `<!-- generated:… -->` markers are produced from code; do not edit them by hand. The tables of
  `docs/config.md` come from `Vars` in `internal/config/vars.go`: a new variable or default is a line there, then
  `go test ./internal/config -run TestUnitDocIsCurrent -update`. `go test` fails on a stale table, on a variable read
  but not declared, and on one declared but never read.
