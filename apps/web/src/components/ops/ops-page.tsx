"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { opsJob, opsUsage, type OpsJobView, type OpsUsage } from "@/lib/api/client";
import {
  drilldownView,
  isEmpty,
  modelRows,
  scanView,
  stepRows,
  totalsView,
  windowLabel,
  windowSince,
  type OpsWindow,
  type ScanView,
} from "@/lib/ops/view";

const WINDOWS: OpsWindow[] = ["24h", "7d", "today"];

function Card({
  label,
  value,
  hint,
}: Readonly<{ label: string; value: string; hint?: string }>) {
  return (
    <div className="rounded-xl border border-(--line) bg-white/60 px-4 py-3">
      <p className="text-[0.7rem] font-medium uppercase tracking-[0.15em] text-(--muted)">
        {label}
      </p>
      <p className="mt-1 text-xl font-semibold text-(--ink)">{value}</p>
      {hint ? <p className="mt-1 text-xs text-(--muted)">{hint}</p> : null}
    </div>
  );
}

function Drilldown({
  view,
  onClose,
}: Readonly<{ view: OpsJobView; onClose: () => void }>) {
  const summary = drilldownView(view);

  return (
    <section className="rounded-2xl border border-(--line) bg-white/60 p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold text-(--ink)">
          Job {summary.jobId.slice(0, 8)} · {summary.status}
        </h2>
        <button
          type="button"
          onClick={onClose}
          className="rounded-full border border-(--line) px-3 py-1 text-xs font-medium"
        >
          Close
        </button>
      </div>
      <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-(--muted)">Step</dt>
          <dd>{summary.step}</dd>
        </div>
        <div>
          <dt className="text-(--muted)">Report</dt>
          <dd>{summary.score ? `${summary.score} (${summary.band})` : "none"}</dd>
        </div>
        <div>
          <dt className="text-(--muted)">Calls</dt>
          <dd>
            {summary.calls} ({summary.failures} failed)
          </dd>
        </div>
        <div>
          <dt className="text-(--muted)">Decisions</dt>
          <dd>{summary.decisions.join(", ") || "none"}</dd>
        </div>
        <div>
          <dt className="text-(--muted)">Artefacts</dt>
          <dd>{summary.artifacts}</dd>
        </div>
        {summary.error ? (
          <div>
            <dt className="text-(--muted)">Error</dt>
            <dd className="text-(--bad)">{summary.error}</dd>
          </div>
        ) : null}
      </dl>
      {summary.tasks.length > 0 ? (
        <ul className="mt-3 space-y-1 text-sm">
          {summary.tasks.map((task) => (
            <li key={task.title} className="flex flex-wrap justify-between gap-2">
              <span>{task.title}</span>
              <span className="text-(--muted)">
                {task.role} · {task.status}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

/**
 * The scan's own quality (T-070): four counts and three rates, never a term. It is a separate
 * section from the ledger because it is a different question — *how well did the scan place what
 * the JD asked for?* — and because it survives the extraction calls leaving the ledger.
 */
function ScanSection({ view }: Readonly<{ view: ScanView }>) {
  return (
    <section className="rounded-2xl border border-(--line) bg-white/60 p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          Scan diagnostics
        </h2>
        <p className="text-xs text-(--muted)">Counts and ratios only — no document text.</p>
      </div>
      {view.available ? (
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Card label="Scans" value={view.scans} hint="one row per analysis" />
          <Card label="Requirements" value={view.requirements} />
          <Card
            label="Catalogue hit rate"
            value={view.catalogueHit.value}
            hint={view.catalogueHit.hint}
          />
          <Card
            label="Ambiguity rate"
            value={view.ambiguity.value}
            hint={view.ambiguity.hint}
          />
          <Card
            label="Unmatched terms"
            value={view.unmatched.value}
            hint={view.unmatched.hint}
          />
        </div>
      ) : (
        <p className="mt-2 text-sm text-(--muted)">No scan diagnostics in this window.</p>
      )}
    </section>
  );
}

function UsageTables({
  usage,
  onOpenJob,
}: Readonly<{ usage: OpsUsage; onOpenJob: (jobId: string) => void }>) {
  const totals = totalsView(usage);
  const models = modelRows(usage);
  const steps = stepRows(usage);

  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Card label="Calls" value={totals.calls} />
        <Card label="Tokens" value={totals.tokens} />
        <Card label="Failures" value={totals.failures} hint={totals.failureRate} />
        <Card label="Spend" value={totals.cost} />
      </div>

      <section className="rounded-2xl border border-(--line) bg-white/60 p-5">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          Per model
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-[0.1em] text-(--muted)">
              <tr>
                <th className="py-2 pr-3">Model</th>
                <th className="py-2 pr-3">Calls</th>
                <th className="py-2 pr-3">Tokens</th>
                <th className="py-2 pr-3">Failures</th>
                <th className="py-2 pr-3">p50</th>
                <th className="py-2 pr-3">p95</th>
                <th className="py-2 pr-3">Spend</th>
                <th className="py-2">Jobs</th>
              </tr>
            </thead>
            <tbody>
              {models.map((row) => (
                <tr key={`${row.model}-${row.role}`} className="border-t border-(--line)">
                  <td className="py-2 pr-3">
                    <span className="font-medium">{row.model}</span>
                    <span className="block text-xs text-(--muted)">
                      {row.provider} · {row.role}
                    </span>
                  </td>
                  <td className="py-2 pr-3">{row.calls}</td>
                  <td className="py-2 pr-3">{row.tokens}</td>
                  <td className="py-2 pr-3">
                    {row.failures} ({row.failureRate})
                  </td>
                  <td className="py-2 pr-3">{row.p50}</td>
                  <td className="py-2 pr-3">{row.p95}</td>
                  <td className="py-2 pr-3">{row.cost}</td>
                  <td className="py-2">
                    <div className="flex flex-wrap gap-2">
                      {row.jobs.map((job) => (
                        <button
                          key={job.jobId}
                          type="button"
                          onClick={() => onOpenJob(job.jobId)}
                          className="rounded-full bg-(--pill) px-2 py-0.5 font-mono text-xs"
                          title={`${job.calls} calls, ${job.failures} failed`}
                        >
                          {job.jobId.slice(0, 8)}
                        </button>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="rounded-2xl border border-(--line) bg-white/60 p-5">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          Per step
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-[0.1em] text-(--muted)">
              <tr>
                <th className="py-2 pr-3">Step</th>
                <th className="py-2 pr-3">Calls</th>
                <th className="py-2 pr-3">Tokens</th>
                <th className="py-2 pr-3">Failures</th>
                <th className="py-2 pr-3">Mean</th>
                <th className="py-2 pr-3">p50</th>
                <th className="py-2">p95</th>
              </tr>
            </thead>
            <tbody>
              {steps.map((row) => (
                <tr key={row.step} className="border-t border-(--line)">
                  <td className="py-2 pr-3 font-mono text-xs">{row.step}</td>
                  <td className="py-2 pr-3">{row.calls}</td>
                  <td className="py-2 pr-3">{row.tokens}</td>
                  <td className="py-2 pr-3">
                    {row.failures} ({row.failureRate})
                  </td>
                  <td className="py-2 pr-3">{row.mean}</td>
                  <td className="py-2 pr-3">{row.p50}</td>
                  <td className="py-2">{row.p95}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

export function OpsPage() {
  const [range, setRange] = useState<OpsWindow>("24h");
  const [openJob, setOpenJob] = useState<string | null>(null);

  const usageQuery = useQuery({
    queryKey: ["ops-usage", range],
    queryFn: () => opsUsage(windowSince(range)),
    retry: false,
  });
  const jobQuery = useQuery({
    queryKey: ["ops-job", openJob],
    queryFn: () => opsJob(openJob ?? ""),
    enabled: openJob !== null,
    retry: false,
  });

  const usage = usageQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <p className="text-sm text-(--muted)">
          Local operator view — spend, latency and the scan&apos;s own quality. No user content.
        </p>
        <div className="flex gap-2" role="group" aria-label="Window">
          {WINDOWS.map((kind) => (
            <button
              key={kind}
              type="button"
              aria-pressed={range === kind}
              onClick={() => setRange(kind)}
              className={`rounded-full px-3 py-1 text-xs font-medium ${
                range === kind ? "bg-(--ink) text-(--paper)" : "bg-(--pill) text-(--ink)"
              }`}
            >
              {windowLabel(kind)}
            </button>
          ))}
        </div>
      </div>

      <p className="text-xs text-(--muted)">
        Window:{" "}
        {usage
          ? `${new Date(usage.since).toLocaleString()} → ${new Date(usage.until).toLocaleString()}`
          : windowLabel(range)}
      </p>

      {usageQuery.isError ? (
        <p role="alert" className="text-sm text-(--bad)">
          The operations data could not be loaded.
        </p>
      ) : null}

      {usageQuery.isPending ? <p className="text-sm text-(--muted)">Loading…</p> : null}

      {usage ? <ScanSection view={scanView(usage.scan)} /> : null}

      {usage && isEmpty(usage) ? (
        <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
          <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
            No calls in this window
          </h2>
          <p className="mt-2 text-sm text-(--muted)">
            Run an analysis, or widen the window. The ledger stays empty until a model is called.
          </p>
        </section>
      ) : null}

      {usage && !isEmpty(usage) ? (
        <UsageTables usage={usage} onOpenJob={setOpenJob} />
      ) : null}

      {openJob ? (
        jobQuery.isError ? (
          <p role="alert" className="text-sm text-(--bad)">
            The job&apos;s run view could not be loaded.
          </p>
        ) : jobQuery.data ? (
          <Drilldown view={jobQuery.data} onClose={() => setOpenJob(null)} />
        ) : (
          <p className="text-sm text-(--muted)">Loading the job…</p>
        )
      ) : null}
    </div>
  );
}
