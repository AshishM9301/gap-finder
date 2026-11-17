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
import { failureOf } from "@/lib/report/progress";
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
import { ProgressCard } from "./progress";
import { ReportTabs } from "./report-tabs";
import { ScoreHeader } from "./score-header";
import { ReportSkeleton } from "./skeleton";

const TERMINAL = new Set(["done", "failed", "cancelled"]);

/**
 * The loader and the report share this frame (T-049): the skeleton occupies the report's own
 * container, so nothing jumps when the report arrives — and a failure stays in the same frame,
 * with its trail.
 */
const REPORT_FRAME = "space-y-6";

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
          // The clock is stamped here, at arrival: the model never reads `Date.now()` (T-049).
          setProgress((state) => applyEvent(state, event, Date.now()));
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
    const failure = failureOf(progress, phase);
    body = (
      <div className={REPORT_FRAME}>
        {/* The trail stays: the user needs to see what was running when it died (T-049). */}
        <ProgressCard state={progress} percent={job.progress_pct} status={job.status} />
        <section className="rounded-2xl border border-red-300 bg-red-50 p-6">
          <h2 className="text-lg font-semibold text-(--ink)">The analysis failed</h2>
          {/* The step it died in comes from the trail — `job.step` is the literal "failed" by now. */}
          {failure ? <p className="mt-2 text-sm text-(--muted)">{failure.line}</p> : null}
          <p className="mt-2 text-sm text-(--muted)">{job.error ?? "The analysis failed."}</p>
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
      </div>
    );
  } else if (phase === "cancelled") {
    body = (
      <div className={REPORT_FRAME}>
        <ProgressCard state={progress} percent={job.progress_pct} status={job.status} />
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
      </div>
    );
  } else if (phase === "done" && report) {
    body = (
      <div className={REPORT_FRAME}>
        <ScoreHeader report={report} />
        <CoverageNote report={report} />
        <ReportTabs report={report} />
      </div>
    );
  } else if (phase === "done") {
    body = <p className="text-sm text-(--muted)">Loading the report…</p>;
  } else {
    body = (
      <div className={REPORT_FRAME}>
        <ProgressCard state={progress} percent={job.progress_pct} status={job.status} />
        <ReportSkeleton />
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
