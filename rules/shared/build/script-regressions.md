- Script regressions resolve the pinned shared source with `scripts/common_ci.py`: the initial setup needs GitHub access,
  or an intact prepopulated `.finassist-ci/<revision>` cache. Offline execution also needs the already resolved
  tool/module dependencies listed above; the isolated bootstrap fixtures themselves use local Git after setup.
