"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import {
  downloadPath,
  getJob,
  getJobResult,
  openJobEvents,
  type JobReport,
  type JobStatus,
} from "@/lib/api/client";
import {
  applyEvent,
  initialProgress,
  jobPhase,
  reportHeartbeat,
  type ProgressState,
} from "@/lib/report/view";
import { markSessionActive } from "@/lib/session/active";
import { useSessionHeartbeat } from "@/lib/session/use-session-heartbeat";
import { EndSession } from "../end-session";
import { PreviousAnalyses } from "../previous-analyses";
import { CoverageNote } from "./coverage-note";
import { NewJdPanel } from "./new-jd-panel";
import { ReportTabs } from "./report-tabs";
import { ScoreHeader } from "./score-header";

const TERMINAL = new Set(["done", "failed", "cancelled"]);

function Downloads({ jobId }: Readonly<{ jobId: string }>) {
  return (
    <div className="flex flex-wrap gap-2">
      <a
        className="rounded-full border border-(--line) px-4 py-2 text-sm font-medium text-(--ink) hover:border-(--ink)"
        href={downloadPath(jobId, "md")}
        download
      >
        Download Markdown
      </a>
      <a
        className="rounded-full border border-(--line) px-4 py-2 text-sm font-medium text-(--ink) hover:border-(--ink)"
        href={downloadPath(jobId, "json")}
        download
      >
        Download JSON
      </a>
    </div>
  );
}

function Progress({ state }: Readonly<{ state: ProgressState }>) {
  return (
    <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          Analysis
        </h2>
        <span className="font-mono text-sm text-(--ink)">{state.percent}%</span>
      </div>
      <progress className="mt-3 h-2 w-full" value={state.percent} max={100}>
        {state.percent}%
      </progress>
      {state.steps.length > 0 ? (
        <ol className="mt-4 space-y-2 text-sm">
          {state.steps.map((step) => (
            <li key={step.seq} className="flex flex-wrap items-baseline gap-2">
              <span className="font-mono text-xs text-(--muted)">{step.step}</span>
              <span className="text-(--muted)">{step.message}</span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="mt-4 text-sm text-(--muted)">Waiting for the worker…</p>
      )}
    </section>
  );
}

export function ReportPage({ jobId }: Readonly<{ jobId: string }>) {
  const router = useRouter();
  const [job, setJob] = useState<JobStatus | null>(null);
  const [progress, setProgress] = useState<ProgressState>(initialProgress);
  const [report, setReport] = useState<JobReport | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [newJdOpen, setNewJdOpen] = useState(false);
  const finished = useRef(false);

  useEffect(() => {
    let active = true;
    let source: EventSource | null = null;

    async function loadReport() {
      try {
        const result = await getJobResult(jobId);
        if (active) {
          setReport(result);
        }
      } catch {
        if (active) {
          setProblem("The report could not be loaded.");
        }
      }
    }

    async function refresh() {
      if (finished.current) {
        return;
      }
      try {
        const current = await getJob(jobId);
        if (!active) {
          return;
        }
        markSessionActive();
        setJob(current);
        if (current.status === "done") {
          finished.current = true;
          source?.close();
          await loadReport();
        } else if (TERMINAL.has(current.status)) {
          finished.current = true;
          source?.close();
        }
      } catch {
        if (active) {
          setProblem("This analysis could not be loaded.");
        }
      }
    }

    async function start() {
      await refresh();
      if (!active || finished.current) {
        return;
      }
      source = openJobEvents(jobId, {
        onEvent: (event) => {
          setProgress((state) => applyEvent(state, event));
          if (event.step === "done" || event.status === "failed") {
            source?.close();
            void refresh();
          }
        },
      });
    }

    void start();
    const interval = window.setInterval(() => {
      void refresh();
    }, 1500);

    return () => {
      active = false;
      finished.current = true;
      source?.close();
      window.clearInterval(interval);
    };
  }, [jobId]);

  const phase = jobPhase(job?.status);

  // The report view is activity (AD-014): a reader must not be swept out of their report.
  // It also marks the tab's session active, so the analyses list may ask for the session's jobs.
  useSessionHeartbeat({ keepAlive: reportHeartbeat(phase).keepAlive });

  let body: React.ReactNode;

  if (problem) {
    body = (
      <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
        <h2 className="text-lg font-semibold text-(--ink)">Something went wrong</h2>
        <p className="mt-2 text-sm text-(--muted)">{problem}</p>
        <Link
          className="mt-4 inline-block text-sm underline decoration-(--line) underline-offset-4"
          href="/"
        >
          Start again
        </Link>
      </section>
    );
  } else if (!job) {
    body = <p className="text-sm text-(--muted)">Loading the analysis…</p>;
  } else if (phase === "failed") {
    body = (
      <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
        <h2 className="text-lg font-semibold text-(--ink)">The analysis failed</h2>
        <p className="mt-2 text-sm text-(--muted)">
          {job.error ?? "The analysis failed."}
        </p>
        <p className="mt-2 text-xs text-(--muted)">
          Nothing was kept: your file and the job description are still deleted when the session
          ends.
        </p>
        <Link
          className="mt-4 inline-block text-sm underline decoration-(--line) underline-offset-4"
          href="/"
        >
          Start again
        </Link>
      </section>
    );
  } else if (phase === "cancelled") {
    body = (
      <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
        <h2 className="text-lg font-semibold text-(--ink)">Analysis cancelled</h2>
        <p className="mt-2 text-sm text-(--muted)">You cancelled this run.</p>
        <Link
          className="mt-4 inline-block text-sm underline decoration-(--line) underline-offset-4"
          href="/"
        >
          Start again
        </Link>
      </section>
    );
  } else if (phase === "done" && report) {
    body = (
      <div className="space-y-6">
        <ScoreHeader report={report} />
        <CoverageNote report={report} />
        <ReportTabs report={report} />
      </div>
    );
  } else if (phase === "done") {
    body = <p className="text-sm text-(--muted)">Loading the report…</p>;
  } else {
    body = (
      <div className="space-y-4">
        <p className="text-sm text-(--muted)">
          {phase === "queued"
            ? "Queued — a worker will pick this up shortly."
            : "Running — the report appears here when the analysis finishes."}
        </p>
        <Progress state={{ ...progress, percent: job.progress_pct }} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            aria-expanded={newJdOpen}
            aria-controls="new-jd"
            onClick={() => setNewJdOpen((open) => !open)}
            className="rounded-full bg-(--ink) px-4 py-2 text-sm font-medium text-(--paper)"
          >
            New JD
          </button>
          {phase === "done" && report ? <Downloads jobId={jobId} /> : null}
        </div>
        <EndSession onEnded={() => router.push("/")} />
      </div>

      {newJdOpen ? (
        <div id="new-jd">
          <NewJdPanel
            documentId={job?.document_id ?? null}
            onCancel={() => setNewJdOpen(false)}
            onStarted={(created) => {
              setNewJdOpen(false);
              router.push(`/analysis/${created}`);
            }}
          />
        </div>
      ) : null}

      {body}

      <PreviousAnalyses currentJobId={jobId} />
    </div>
  );
}
