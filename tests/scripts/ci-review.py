#!/usr/bin/env python3
"""Record the critical path of a completed GitHub Actions run in an append-only log (CIQ-06).

Usage:
  ci-review.py --self-test
  ci-review.py --append docs/ci-reviews/LOG.md --run RUN_ID
  ci-review.py --defer "REASON" --run RUN_ID

--self-test reads the committed fixture tests/data/ci-review/run-50421556897.json and never reaches
the network. --append reads the run and its jobs with `gh api` and inserts one row below the last
row of the log's `## Runs` table. --defer writes a dated row for a run whose job timestamps are null;
it never invents a timing value. A duplicate run ID is refused and an existing row is never edited.

The fixture is a bounded, sanitized capture. It proves deterministic logic. It does not prove live
GitHub permissions.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests/data/ci-review/run-50421556897.json"
SOURCES = ROOT / "tests/data/ci-review/SOURCES.md"
DEFAULT_LOG = ROOT / "docs/ci-reviews/LOG.md"
REPOSITORY = "szTheory/gabbaboy"
RUNS_HEADING = "## Runs"
MAX_FIXTURE_BYTES = 262144
EXPECTED_WALL_SECONDS = 2088
EXPECTED_CRITICAL_SECONDS = 2031
EXPECTED_SLOWEST_STEP_SECONDS = 1939
EXPECTED_SLOWEST_JOB = "linux-asan-ubsan-tests"
EXPECTED_SLOWEST_STEP = "Run and verify nonempty test inventory shard"


class Refused(Exception):
    """The requested row cannot be written without inventing or rewriting evidence."""


def parse_time(value):
    if not isinstance(value, str) or not value:
        return None
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def format_minutes(seconds):
    """Round half up to one decimal of a minute (2088 s -> 34.8 min)."""
    tenths = (int(seconds) + 3) // 6
    return "%d.%d min" % (tenths // 10, tenths % 10)


def timing(run, jobs):
    """Return measured wall, critical path and slowest step for one run."""
    created = parse_time(run.get("created_at"))
    updated = parse_time(run.get("updated_at"))
    if created is None or updated is None:
        raise Refused("run timestamps are null")
    if not jobs:
        raise Refused("run has no jobs")

    wall = (updated - created).total_seconds()
    longest = None
    slowest = None
    steps_seen = 0
    job_seconds = {}
    for job in jobs:
        started = parse_time(job.get("started_at"))
        completed = parse_time(job.get("completed_at"))
        if started is None or completed is None:
            if job.get("conclusion") == "skipped":
                continue
            raise Refused("job %r has null timestamps" % (job.get("name"),))
        duration = (completed - started).total_seconds()
        job_seconds[job.get("name")] = duration
        if longest is None or duration > longest[0]:
            longest = (duration, job.get("name"))
        for step in job.get("steps") or []:
            step_started = parse_time(step.get("started_at"))
            step_completed = parse_time(step.get("completed_at"))
            if step_started is None or step_completed is None:
                if step.get("conclusion") == "skipped":
                    continue
                raise Refused("step %r in job %r has null timestamps"
                              % (step.get("name"), job.get("name")))
            steps_seen += 1
            duration = (step_completed - step_started).total_seconds()
            if slowest is None or duration > slowest[0]:
                slowest = (duration, step.get("name"), job.get("name"))
    if longest is None:
        raise Refused("run has no timed jobs")
    if slowest is None:
        raise Refused("run has no timed steps")
    return {
        "wall": wall,
        "critical": longest[0],
        "longest_job": longest[1],
        "slowest_step": slowest[0],
        "slowest_step_name": slowest[1],
        "slowest_step_job": slowest[2],
        "steps": steps_seen,
        "jobs": job_seconds,
    }


def row_date(run):
    created = parse_time(run.get("created_at"))
    if created is None:
        raise Refused("run created_at is null")
    return created.date().isoformat()


def sanitized_cell(value, label):
    """Collapse whitespace and refuse a cell that would add Markdown table columns."""
    text = " ".join(str(value).split())
    if "|" in text:
        raise Refused("%s must not contain '|'" % label)
    return text


def measured_row(run, measured):
    return "| %s | %s | %s | %s | %s (%s) | %s (%d s) | taken |" % (
        run["id"],
        row_date(run),
        format_minutes(measured["wall"]),
        format_minutes(measured["critical"]),
        sanitized_cell(measured["longest_job"], "a measured job name"),
        format_minutes(measured["critical"]),
        sanitized_cell(measured["slowest_step_name"], "a measured step name"),
        int(measured["slowest_step"]),
    )


def deferred_row(run_id, reason, date):
    if not isinstance(reason, str) or not reason.strip():
        raise Refused("a deferral needs a reason")
    reason = " ".join(reason.split())
    if "|" in reason:
        raise Refused("a deferral reason must not contain '|'")
    return "| %s | %s | deferred | deferred | deferred | deferred | declined: %s |" % (
        run_id, date, reason)


def split_row(line):
    stripped = line.strip()
    if not (stripped.startswith("|") and stripped.endswith("|")):
        return None
    return [cell.strip() for cell in stripped[1:-1].split("|")]


def runs_table(lines):
    try:
        heading = next(index for index, line in enumerate(lines) if line.strip() == RUNS_HEADING)
    except StopIteration:
        raise Refused("log has no '%s' section" % RUNS_HEADING) from None
    start = None
    for index in range(heading + 1, len(lines)):
        if lines[index].startswith("|"):
            start = index
            break
    if start is None:
        raise Refused("log has no table under '%s'" % RUNS_HEADING)
    end = start
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    if end - start < 2:
        raise Refused("log table needs a header and a separator row")
    return start, end


def append_line(text, line, run_id):
    lines = text.splitlines()
    start, end = runs_table(lines)
    for existing in lines[start + 2:end]:
        cells = split_row(existing)
        if cells and cells[0] == str(run_id):
            raise Refused("run %s is already recorded" % run_id)
    lines.insert(end, line)
    return "\n".join(lines) + "\n"


def read_log(path):
    return Path(path).read_text(encoding="utf-8")


def write_log(path, text):
    path = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix=".%s." % path.name, suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def gh_api(endpoint):
    result = subprocess.run(["gh", "api", endpoint], capture_output=True, text=True,
                            check=False, timeout=60)
    if result.returncode != 0:
        raise Refused("gh api %s failed: %s" % (endpoint, result.stderr.strip()[:200]))
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        raise Refused("gh api %s returned invalid JSON" % endpoint) from None


def fetch_run(run_id):
    run = gh_api("repos/%s/actions/runs/%s" % (REPOSITORY, run_id))
    response = gh_api("repos/%s/actions/runs/%s/jobs?per_page=100" % (REPOSITORY, run_id))
    jobs = response.get("jobs") or []
    total = response.get("total_count", len(jobs))
    if isinstance(total, int) and total > len(jobs):
        raise Refused("run %s has more than 100 jobs; refusing an incomplete capture" % run_id)
    return run, jobs


def fixture_digest():
    text = SOURCES.read_text(encoding="utf-8")
    match = re.search(r"run-50421556897\.json sha256: ([0-9a-f]{64})", text)
    if not match:
        raise Refused("SOURCES.md does not pin the fixture digest")
    return match.group(1)


def load_fixture():
    raw = FIXTURE.read_bytes()
    if len(raw) > MAX_FIXTURE_BYTES:
        raise Refused("fixture exceeds its byte bound")
    fixture = json.loads(raw.decode("utf-8"))
    if (fixture.get("schema_version") != 1 or fixture.get("kind") != "ci-review-run"
            or fixture.get("repository") != REPOSITORY):
        raise Refused("fixture header differs from the documented capture")
    return raw, fixture


def self_test():
    controls = 0
    raw, fixture = load_fixture()
    if hashlib.sha256(raw).hexdigest() != fixture_digest():
        print("ci-review self-test FAIL fixture digest differs from SOURCES.md")
        return 1
    controls += 1

    measured = timing(fixture["run"], fixture["jobs"])
    if (measured["wall"], measured["critical"], measured["slowest_step"]) != (
            EXPECTED_WALL_SECONDS, EXPECTED_CRITICAL_SECONDS, EXPECTED_SLOWEST_STEP_SECONDS):
        print("ci-review self-test FAIL timing wall=%r critical=%r slowest_step=%r"
              % (measured["wall"], measured["critical"], measured["slowest_step"]))
        return 1
    if (measured["longest_job"], measured["slowest_step_name"]) != (
            EXPECTED_SLOWEST_JOB, EXPECTED_SLOWEST_STEP):
        print("ci-review self-test FAIL slowest names job=%r step=%r"
              % (measured["longest_job"], measured["slowest_step_name"]))
        return 1
    if measured["jobs"].get("native-linux-x64") != 1407:
        print("ci-review self-test FAIL per-job duration native-linux-x64=%r"
              % (measured["jobs"].get("native-linux-x64"),))
        return 1
    if (format_minutes(measured["wall"]), format_minutes(measured["critical"])) != (
            "34.8 min", "33.9 min"):
        print("ci-review self-test FAIL formatted wall=%r critical=%r"
              % (format_minutes(measured["wall"]), format_minutes(measured["critical"])))
        return 1
    controls += 1

    base = ("# log\n\n## Runs\n\n"
            "| Run | Date | Wall | Critical path | Slowest job | Slowest step | Verdict |\n"
            "|---|---|---|---|---|---|---|\n")
    first = measured_row(fixture["run"], measured)
    text = append_line(base, first, fixture["run"]["id"])
    if text.splitlines()[-1] != first:
        print("ci-review self-test FAIL append did not insert below the last row")
        return 1
    second_run = dict(fixture["run"], id=fixture["run"]["id"] + 1)
    second = measured_row(second_run, measured)
    text = append_line(text, second, second_run["id"])
    if text.splitlines()[-2:] != [first, second]:
        print("ci-review self-test FAIL equal-date rows did not remain separate and ordered")
        return 1
    controls += 1

    before = text
    try:
        append_line(text, first, fixture["run"]["id"])
    except Refused:
        pass
    else:
        print("ci-review self-test FAIL duplicate run ID was accepted")
        return 1
    if text != before:
        print("ci-review self-test FAIL duplicate refusal rewrote the log")
        return 1
    controls += 1

    deferred = deferred_row(50365700142, "job timestamps are null in the GitHub API response",
                            "2026-12-19")
    cells = split_row(deferred)
    if (cells[0] != "50365700142" or cells[1] != "2026-12-19"
            or cells[2:6] != ["deferred"] * 4
            or not cells[6].startswith("declined: job timestamps are null")):
        print("ci-review self-test FAIL deferral row shape")
        return 1
    text = append_line(text, deferred, 50365700142)
    if text.splitlines()[-1] != deferred:
        print("ci-review self-test FAIL deferral row was not appended")
        return 1
    controls += 1

    before = text
    try:
        append_line(text, deferred, 50365700142)
    except Refused:
        pass
    else:
        print("ci-review self-test FAIL duplicate deferral was accepted")
        return 1
    if text != before:
        print("ci-review self-test FAIL duplicate deferral refusal rewrote the log")
        return 1
    controls += 1

    piped = dict(measured, slowest_step_name="Run | report")
    try:
        measured_row(fixture["run"], piped)
    except Refused:
        pass
    else:
        print("ci-review self-test FAIL a '|' in a measured step name was accepted")
        return 1
    controls += 1

    print("ci-review self-test pass controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Record a GitHub Actions run's critical path.")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--append", metavar="LOG")
    modes.add_argument("--defer", metavar="REASON")
    parser.add_argument("--run", type=int)
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.append:
            if args.run is None:
                parser.error("--append requires --run")
            run, jobs = fetch_run(args.run)
            line = measured_row(run, timing(run, jobs))
            write_log(args.append, append_line(read_log(args.append), line, args.run))
            print("ci-review appended run=%s" % args.run)
            return 0
        if args.run is None:
            parser.error("--defer requires --run")
        date = dt.datetime.now(dt.timezone.utc).date().isoformat()
        line = deferred_row(args.run, args.defer, date)
        write_log(DEFAULT_LOG, append_line(read_log(DEFAULT_LOG), line, args.run))
        print("ci-review deferred run=%s" % args.run)
        return 0
    except Refused as error:
        print("ci-review refused: %s" % error, file=sys.stderr)
        return 1
    except (OSError, subprocess.SubprocessError) as error:
        print("ci-review tool-error: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
