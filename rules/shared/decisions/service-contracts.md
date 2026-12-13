- Contracts: `fin-assist/contracts` — `docs/api.md` (REST), `docs/grpc-api.md` (services, call models, metadata,
  errors, idempotency, outbox, transport), `docs/calc.md` (calculations), `proto/`. The service imports the generated
  module `github.com/fin-assist/contracts/gen/go` (messages, gRPC, `finerr`) at a tag `gen/go/vX.Y.Z`. A service
  never defines its own `.proto`, error codes or REST fields: a change goes to `contracts` first (its own FIN issue
  and PR), then the service bumps the module.
