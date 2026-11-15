"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import { listJobs } from "@/lib/api/client";

function statusLine(status: string): string {
  if (status === "done") return "done";
  if (status === "failed") return "failed";
  if (status === "cancelled") return "cancelled";
  return "in progress";
}

export function PreviousAnalyses() {
  const { data, isPending } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => listJobs(),
    retry: false,
  });

  return (
    <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
      <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
        This session&apos;s analyses
      </h2>

      {isPending ? <p className="mt-3 text-sm text-(--muted)">Loading…</p> : null}

      {!isPending && (!data || data.length === 0) ? (
        <p className="mt-3 text-sm text-(--muted)">No analyses yet.</p>
      ) : null}

      {data && data.length > 0 ? (
        <ul className="mt-3 space-y-2">
          {data.map((job) => (
            <li
              key={job.id}
              className="flex flex-wrap items-baseline justify-between gap-3 text-sm"
            >
              <Link
                className="underline decoration-(--line) underline-offset-4 hover:text-(--ink)"
                href={`/analysis/${job.id}`}
              >
                {job.status === "done" && job.score !== null && job.score !== undefined
                  ? `${job.score.toFixed(1)} / 100 · ${job.band ?? "unrated"}`
                  : `Analysis ${job.id.slice(0, 8)} · ${statusLine(job.status)}`}
              </Link>
              <span className="text-(--muted)">{new Date(job.created_at).toLocaleString()}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
