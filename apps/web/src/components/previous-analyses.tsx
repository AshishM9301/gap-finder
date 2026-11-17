"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";

import { listJobs } from "@/lib/api/client";
import { analysisRows } from "@/lib/report/analyses";
import { hasActiveSession, onSessionActiveChange } from "@/lib/session/active";

/**
 * The session's analyses — its history, not an archive (it dies with the session, T-012).
 * Each row is what the job is worth opening for: the score and band, the progress while it runs,
 * or the fixed sentence when it failed (`T-046`). Clicking one opens its report.
 */
export function PreviousAnalyses({ currentJobId }: Readonly<{ currentJobId?: string }>) {
  // Nothing is asked until this tab has a session: a first load must be silent (the API answers
  // 404 for every session-scoped route without one).
  const active = useSyncExternalStore(
    onSessionActiveChange,
    hasActiveSession,
    () => false,
  );

  const { data, isPending } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => listJobs(),
    enabled: active,
    retry: false,
    // The current analysis may still be running: keep the list honest without a tight loop.
    refetchInterval: 5000,
  });

  if (!active) {
    return null;
  }

  const rows = analysisRows(data ?? [], currentJobId);

  return (
    <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
      <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
        This session&apos;s analyses
      </h2>

      {isPending ? (
        <div aria-hidden className="mt-3 space-y-2">
          <div className="h-4 w-2/3 rounded bg-(--pill) motion-safe:animate-pulse" />
          <div className="h-4 w-1/2 rounded bg-(--pill) motion-safe:animate-pulse" />
        </div>
      ) : null}
      {isPending ? <p className="sr-only">Loading this session&apos;s analyses.</p> : null}

      {!isPending && rows.length === 0 ? (
        <p className="mt-3 text-sm text-(--muted)">No analyses yet.</p>
      ) : null}

      {rows.length > 0 ? (
        <ul className="mt-3 space-y-2">
          {rows.map((row) => (
            <li
              key={row.id}
              className="flex flex-wrap items-baseline justify-between gap-3 text-sm"
            >
              <div className="flex flex-col">
                <Link
                  aria-current={row.current ? "true" : undefined}
                  className={`underline decoration-(--line) underline-offset-4 hover:text-(--ink) ${
                    row.current ? "font-semibold" : ""
                  }`}
                  href={row.href}
                >
                  {row.label}
                </Link>
                {row.detail ? (
                  <span className="text-xs text-(--muted)">{row.detail}</span>
                ) : null}
              </div>
              <span className="text-(--muted)">
                {new Date(row.createdAt).toLocaleString()}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
