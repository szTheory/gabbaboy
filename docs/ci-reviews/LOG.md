# CI critical-path review log

This append-only log records the measured critical path of one completed GitHub Actions `ci` run
per row, so a CI change can be compared with the run that preceded it. `tests/scripts/ci-review.py`
inserts each row below the last row of the `## Runs` table; it refuses a duplicate run ID and never
edits an existing row.

## Runs

| Run | Date | Wall | Critical path | Slowest job | Slowest step | Verdict |
|---|---|---|---|---|---|---|
| 50421556897 | 2026-12-19 | 34.8 min | 33.9 min | linux-asan-ubsan-tests (33.9 min) | Run and verify nonempty test inventory shard (1939 s) | taken |
