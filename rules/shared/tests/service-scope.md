Every change comes with its automated tests in the same PR — not in a follow-up. Three levels, each mandatory:

- **Unit tests — all new code.** Every new or changed function or method with logic (domain rules, usecases,
  mappers, validation, config, helpers, interceptors) has unit tests in its package: no database, no network, fakes
  of the interfaces the code declares; the main path and every branch and error the code handles.
