# CI review run fixture

`run-50421556897.json` is a read-only, sanitized, bounded capture of one completed GitHub Actions
`ci` run for the public repository `szTheory/gabbaboy`, taken from the REST API with `gh api`
(HTTP GET, no mutation). The self-test (`tests/scripts/ci-review.py --self-test`) replays it to
prove deterministic timing arithmetic. It does not prove live GitHub permissions, and it is never
used in place of a completed run: the append path fetches the named run from the API.

- run-50421556897.json sha256: b6d00a8cfca7171c1724a4ffcef63b0a01eedc89c3c574117be730a47f3f92b2
- bytes: 33440 (bound: 262144)
- format: UTF-8 JSON, sorted keys, two-space indent, LF line endings
- capture date: 2026-12-19 UTC
- API version: `X-GitHub-Api-Version: 2022-11-28`

## Endpoints

| Capture key | Endpoint |
|---|---|
| run | `repos/szTheory/gabbaboy/actions/runs/50421556897` |
| jobs | `repos/szTheory/gabbaboy/actions/runs/50421556897/jobs?per_page=100` |

## Sanitization

The capture keeps the run identity and timing fields, and each job's name, conclusion and timing,
plus each step's number, name, conclusion and timing. It drops user objects, URLs, runner names and
labels, check-run and artifact links, commit and pull-request data, and all log text. No email,
local path or credential marker is stored. A self-test asserts the fixture digest recorded above.

## Deferral case

Run 50365700142 is the documented null-timestamp case: `gh api` returned null per-job timestamps.
It is recorded in the log as a dated `declined` row, never as a zero-valued measurement.
