# CI critical-path review log

This append-only log records the measured critical path of one completed GitHub Actions `ci` run
per row, so a CI change can be compared with the run that preceded it. `tests/scripts/ci-review.py`
inserts each row below the last row of the `## Runs` table; it refuses a duplicate run ID and never
edits an existing row.

## Columns

- **Run** — the GitHub Actions run ID. A second row for the same ID is refused.
- **Date** — the run's `created_at` date in UTC.
- **Wall** — `updated_at − created_at`.
- **Critical path** — the longest job duration, `completed_at − started_at`.
- **Slowest job** — the job with that longest duration, with the duration.
- **Slowest step** — the step with the longest duration, with the duration in seconds.
- **Verdict** — `taken` when the run was measured and the timing columns hold measured values;
  `declined` when the run could not be measured (for example, the jobs API returned null
  timestamps), in which case the reason follows the verdict and the timing columns say `deferred`.

A row is never edited or removed. Two rows with equal dates remain separate rows because the run
ID, not the date, identifies a row. The self-test replays a committed fixture with no network; the
append path fetches the named run and refuses to write a row without a completed run.

`docs/ci-reviews/` is inside the docs checker's input prefix, so a pull request that only appends a
row here runs `linux-docs-controls`. That is accepted: this log changes what CI records, so the docs
controls are relevant. `--check-docs-inputs` is unchanged and still covers every `docs/` path.

## Runs

| Run | Date | Wall | Critical path | Slowest job | Slowest step | Verdict |
|---|---|---|---|---|---|---|
| 50421556897 | 2026-12-19 | 34.8 min | 33.9 min | linux-asan-ubsan-tests (33.9 min) | Run and verify nonempty test inventory shard (1939 s) | taken |
| 50365700142 | 2026-12-19 | deferred | deferred | deferred | deferred | declined: job timestamps are null in the GitHub API response |
| 50461242328 | 2026-12-19 | 29.6 min | 28.0 min | linux-asan-ubsan-tests (28.0 min) | Run and verify nonempty test inventory shard (1605 s) | taken |
