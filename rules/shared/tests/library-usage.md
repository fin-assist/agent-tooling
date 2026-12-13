- **Usage tests — the integration guide works.** The library is exercised the way a service uses it, by the steps
  of README «Внедрение»: its migrations applied by the service's rules, its constructor wired with a transaction
  manager like `postgres.DB`, its interceptors in a real gRPC server chain on bufconn, a call made with a generated
  client, and the status code, `ErrorInfo.reason` and metadata asserted against `docs/grpc-api.md`. An `Example…`
  function per main entry point shows the same code in the package docs.
