- Statement files and other uploads: size, element count and nesting depth are bounded; OFX 2.x (XML) is parsed with
  DTD and external entities disabled; a hostile file ends in a handled error, not a panic, a hang or memory growth.
- Trust boundaries: limits, quotas and permissions are enforced here, never left to the client or to `bank-bff`
  alone; `x-client-version` never decides access.
- Secrets in the repository: no real keys, tokens or DSNs with passwords (compose uses throwaway local ones).
