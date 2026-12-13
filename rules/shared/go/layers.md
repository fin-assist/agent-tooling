- Layers: `domain` ← `<feature>` ← adapters ← `cmd`. A usecase declares the interface it needs (consumer side) and
  never imports an adapter, pgx or gRPC; a handler converts messages and calls a usecase; `wire()` connects them.
