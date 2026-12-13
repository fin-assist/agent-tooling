  - Request Claude only when `.github/workflows/claude.yml` is in main. This restriction applies only to Claude;
    request Codex independently when its integration is available.
  - Replies in threads and other comments never mention `@codex` or `@claude`: any mention with text starts them
    again.
