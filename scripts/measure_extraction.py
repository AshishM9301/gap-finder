#!/usr/bin/env python3
"""The extraction baseline: how long an analysis takes, per step, out of the ledger (T-060).

Q6's whole premise is that the clock is **decode, not work** — the number of reasoning calls. This
script measures that from the rows the provider layer already writes: one `llm_calls` row per model
call, with `step` and `latency_ms`. It answers three questions:

  * which steps exist, and what each costs (mean, p95) over the last N analysed jobs;
  * how long a whole analysis takes, end to end (`jobs.finished_at - jobs.created_at`, queue wait
    included);
  * how much of that wall clock the model time actually explains.

Where it runs:

    python scripts/measure_extraction.py                 # from the repo root, project virtualenv
    docker compose exec -T ai python - < scripts/measure_extraction.py   # inside the ai image

**What it prints, and what it never prints.** Counts and timings only. No document text, no JD text,
no filename, no job id: the ledger holds none of the first three, and the report must not become a
user-data view.

**Instant rows are skipped.** A reasoning call takes seconds; the test suite writes its doubles into
the dev database with `latency_ms = 0` (and one with `1`), and a call that took under
`MIN_PROVIDER_LATENCY_MS` decoded nothing at all. Counting them would pull every mean toward zero and
make the baseline meaningless, so they are excluded and the count is printed instead.

The SQL is the ops page's aggregate (`apps/ai/app/api/v1/admin.py::usage`): `avg(latency_ms)` and
`percentile_cont(0.95)` per `step`. The engine is created here and disposed here — nothing outlives
the script.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
from pathlib import Path
from typing import Any

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import create_async_engine

REPO_ROOT = Path(__file__).resolve().parents[1]
DEV_DATABASE_URL = "postgresql+asyncpg://gapfinder:gapfinder@127.0.0.1:5432/gapfinder"

#: A provider call that returned in under a tenth of a second did not decode anything: it is a test
#: double, or a request that failed on the way out. Excluded from the latency statistics, counted in
#: the report.
MIN_PROVIDER_LATENCY_MS = 100

JOBS_SQL = text(
    """
    select id, created_at, finished_at
    from jobs
    where status = 'done' and finished_at is not null
    order by finished_at desc
    limit :limit
    """
)

STEPS_SQL = text(
    """
    select step,
           count(*) as calls,
           coalesce(avg(latency_ms), 0) as mean_ms,
           coalesce(percentile_cont(0.95) within group (order by latency_ms), 0) as p95_ms
    from llm_calls
    where job_id in :ids and latency_ms >= :floor
    group by step
    order by avg(latency_ms) desc
    """
).bindparams(bindparam("ids", expanding=True))

PER_JOB_SQL = text(
    """
    select job_id, sum(latency_ms) as ms
    from llm_calls
    where job_id in :ids and latency_ms >= :floor
    group by job_id
    """
).bindparams(bindparam("ids", expanding=True))

SKIPPED_SQL = text(
    """
    select count(*)
    from llm_calls
    where job_id in :ids and latency_ms < :floor
    """
).bindparams(bindparam("ids", expanding=True))


def _database_url(explicit: str | None) -> tuple[str, str]:
    """Resolve the connection string and say where it came from.

    Host runs read the repo `.env`, whose `DATABASE_URL` names the compose host `postgres` — which
    does not resolve outside the compose network. That single host is rewritten to `127.0.0.1`
    (the port is published), and the rewrite is printed so nobody has to guess which database was
    measured.
    """
    if explicit:
        return explicit, "--database-url"
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"], "$DATABASE_URL"
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "DATABASE_URL" and value.strip():
                url = value.strip()
                if "@postgres:" in url:
                    url = url.replace("@postgres:", "@127.0.0.1:")
                    return url, "the repo .env (host postgres -> 127.0.0.1)"
                return url, "the repo .env"
    return DEV_DATABASE_URL, "the development default"


def _percentile(values: list[float], fraction: float) -> float:
    """Linear interpolation, the same definition as Postgres's `percentile_cont`."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = fraction * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * weight


def _seconds(value: float) -> str:
    minutes, seconds = divmod(round(value), 60)
    return f"{minutes}m {seconds:02d}s"


async def _measure(url: str, limit: int) -> dict[str, Any]:
    engine = create_async_engine(url, pool_pre_ping=True)
    try:
        async with engine.connect() as connection:
            jobs = (await connection.execute(JOBS_SQL, {"limit": limit})).all()
            job_ids = [row.id for row in jobs]
            walls = [(row.finished_at - row.created_at).total_seconds() for row in jobs]

            steps: list[dict[str, Any]] = []
            skipped = 0
            per_job_ms: dict[Any, int] = {}
            if job_ids:
                params = {"ids": job_ids, "floor": MIN_PROVIDER_LATENCY_MS}
                started = await connection.execute(STEPS_SQL, params)
                steps = [
                    {
                        "step": row.step,
                        "calls": int(row.calls),
                        "mean_ms": float(row.mean_ms),
                        "p95_ms": float(row.p95_ms),
                    }
                    for row in started
                ]
                per_job = (await connection.execute(PER_JOB_SQL, params)).all()
                per_job_ms = {row.job_id: int(row.ms) for row in per_job}
                skipped = int(
                    (await connection.execute(SKIPPED_SQL, params)).scalar() or 0
                )
    finally:
        await engine.dispose()

    jobs_count = len(jobs)
    mean_wall = statistics.fmean(walls) if walls else 0.0
    model_seconds = (
        statistics.fmean([per_job_ms.get(job_id, 0) for job_id in job_ids]) / 1000
        if job_ids
        else 0.0
    )
    for entry in steps:
        step_seconds = (
            entry["mean_ms"] * entry["calls"] / 1000 / jobs_count if jobs_count else 0.0
        )
        entry["share"] = step_seconds / mean_wall if mean_wall else 0.0

    return {
        "jobs": jobs_count,
        "since": min((row.created_at for row in jobs), default=None),
        "until": max((row.finished_at for row in jobs), default=None),
        "wall_clock_seconds": {
            "mean": mean_wall,
            "p95": _percentile(walls, 0.95),
            "min": min(walls) if walls else 0.0,
            "max": max(walls) if walls else 0.0,
            "total": sum(walls),
        },
        "steps": steps,
        "model_seconds_per_job": model_seconds,
        "model_share": model_seconds / mean_wall if mean_wall else 0.0,
        "skipped_rows": skipped,
        "timed_calls": sum(entry["calls"] for entry in steps),
    }


def _print_report(report: dict[str, Any], source: str, limit: int) -> None:
    print("gap-finder · the extraction baseline (T-060)")
    print(f"ledger:   {source} · last {limit} analysed jobs")
    if report["since"]:
        print(
            f"window:   {report['since'].isoformat()} .. {report['until'].isoformat()}"
        )
    print(f"jobs:     {report['jobs']} analysed (status=done)")
    print(f"calls:    {report['timed_calls']} timed provider call(s)")

    if not report["jobs"]:
        print()
        print("no analysed job in the ledger yet — nothing to measure.")
        print(
            "This is a valid state, not a failure: run one analysis, then run this again."
        )
        return

    wall = report["wall_clock_seconds"]
    print()
    print("wall clock per job (created_at -> finished_at, queue wait included)")
    print(
        f"  mean {_seconds(wall['mean'])} · p95 {_seconds(wall['p95'])} · "
        f"min {_seconds(wall['min'])} · max {_seconds(wall['max'])}"
    )
    print(f"  total across the window: {_seconds(wall['total'])}")

    if not report["steps"]:
        print()
        print(
            "the analysed jobs carry no timed provider calls (rows under 100 ms are skipped)."
        )
        return

    print()
    print(
        "per step (the ops page's aggregate: avg + percentile_cont(0.95) of latency_ms)"
    )
    print(
        f"  {'step':<24}{'calls':>7}{'mean_ms':>10}{'p95_ms':>10}  share of the average job"
    )
    for entry in report["steps"]:
        print(
            f"  {entry['step']:<24}{entry['calls']:>7}{entry['mean_ms']:>10.0f}"
            f"{entry['p95_ms']:>10.0f}  {entry['share']:>6.1%}"
        )

    print()
    print(
        f"model time per job: {_seconds(report['model_seconds_per_job'])} = "
        f"{report['model_share']:.1%} of the mean wall clock"
    )
    if report["skipped_rows"]:
        print(
            f"skipped {report['skipped_rows']} row(s) under 100 ms: test doubles and instant failures, "
            "which carry no decode time"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Measure the extraction baseline from the llm_calls ledger (T-060)."
    )
    parser.add_argument(
        "--jobs", type=int, default=20, help="how many analysed jobs to include"
    )
    parser.add_argument(
        "--database-url", default=None, help="override the connection string"
    )
    parser.add_argument(
        "--json", action="store_true", help="print the measurement as JSON"
    )
    args = parser.parse_args(argv)

    limit = max(1, args.jobs)
    url, source = _database_url(args.database_url)
    report = asyncio.run(_measure(url, limit))

    if args.json:
        print(
            json.dumps(
                {
                    "ledger": source,
                    "limit": limit,
                    "jobs": report["jobs"],
                    "since": report["since"].isoformat() if report["since"] else None,
                    "until": report["until"].isoformat() if report["until"] else None,
                    "wall_clock_seconds": report["wall_clock_seconds"],
                    "steps": report["steps"],
                    "model_seconds_per_job": report["model_seconds_per_job"],
                    "model_share": report["model_share"],
                    "skipped_rows": report["skipped_rows"],
                },
                indent=2,
                default=str,
            )
        )
    else:
        _print_report(report, source, limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
