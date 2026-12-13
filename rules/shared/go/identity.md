- Identity: the user of a user call is `reqctx.UserID(ctx)` (the verified `sub`), never a request field; a system
  call takes `user_id` from the request. Every new method gets its row in `AccessPolicy()`, copied from
  grpc-api.md 3.3; the server does not start without it.
