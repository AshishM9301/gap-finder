"use client";

import { useEffect, useState } from "react";

import type { JobStatusValue } from "@/lib/api/client";
import {
  BAR_SHIMMER,
  BAR_TRANSITION,
  ROW_CLASS,
  progressView,
} from "@/lib/report/progress";
import { jobPhase, type ProgressState } from "@/lib/report/view";

/**
 * The running analysis (T-049). Three answers, continuously: *alive?* (the pulse and the hint),
 * *what now?* (the current stage, named, with its message), *how far?* (the stage count and the
 * percent the API reported — never an invented one).
 *
 * The clock is only used to say how long ago the last event arrived; the page ticks once a second,
 * which is also what turns "Working on…" into "Still working on… this step takes a while".
 */
export function ProgressCard({
  state,
  percent,
  status,
}: Readonly<{ state: ProgressState; percent: number; status: JobStatusValue | null }>) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const view = progressView(state, { now, percent, phase: jobPhase(status) });
  const running = view.current !== null;

  return (
    <section
      aria-label="Analysis progress"
      className="rounded-2xl border border-(--line) bg-white/60 p-6"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          Analysis
        </h2>
        <p className="flex items-baseline gap-3 text-xs text-(--muted)">
          <span>{view.stepLabel}</span>
          <span className="font-mono text-sm text-(--ink)">{view.percent}%</span>
        </p>
      </div>

      <div
        role="progressbar"
        aria-label="Analysis progress"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={view.percent}
        className="relative mt-3 h-2 w-full overflow-hidden rounded-full bg-(--pill)"
      >
        <div
          className={`h-full rounded-full bg-(--ink) ${BAR_TRANSITION}`}
          style={{ width: `${view.percent}%` }}
        />
        {running ? <div aria-hidden className={BAR_SHIMMER} /> : null}
      </div>

      {view.hint ? (
        <p role="status" aria-live="polite" className="mt-3 text-sm text-(--muted)">
          {view.hint}
        </p>
      ) : null}

      {view.rows.length > 0 ? (
        <ol className="mt-4 space-y-2 text-sm">
          {view.rows.map((row) => (
            <li
              key={row.step}
              data-state={row.state}
              className={`rounded-xl border px-4 py-2 ${ROW_CLASS[row.state]}`}
            >
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <span
                  className={
                    row.state === "current"
                      ? "font-semibold text-(--ink)"
                      : "text-(--muted)"
                  }
                >
                  {row.state === "finished" ? "\u2713 " : null}
                  {row.label}
                </span>
                <span className="text-xs text-(--muted)">{row.ago}</span>
              </div>
              {row.message ? (
                <p className="mt-1 text-xs text-(--muted)">{row.message}</p>
              ) : null}
            </li>
          ))}
        </ol>
      ) : null}
    </section>
  );
}
