  - Claude is requested only once `.github/workflows/claude.yml` is on `main`: comment-triggered workflows run
    from the default branch. Codex review is independent and is requested when its integration is available.
  - Replies in threads and other comments never mention `@codex` or `@claude`: any mention with text starts them
    again.
