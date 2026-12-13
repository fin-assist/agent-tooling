- Script checks first resolve the pinned shared source from GitHub unless its verified cache is already warm.
  A fresh environment needs GitHub access as well as the Go module proxy; cached source alone does not cache Go tools.
