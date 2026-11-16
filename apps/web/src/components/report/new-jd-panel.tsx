"use client";

import { useState } from "react";

import { createJob } from "@/lib/api/client";
import type { JdInput } from "@/lib/api/jobs";
import { newJdRequest, newJdState } from "@/lib/report/new-jd";
import { JdField } from "../jd-field";

/**
 * "New JD" (T-046): the wizard's own JD field, on the report page. Submitting analyses the
 * **same resume** — the request carries the document id the report already knows — and the caller
 * moves to the new job's report, where the progress streams again.
 */
export function NewJdPanel({
  documentId,
  onCancel,
  onStarted,
}: Readonly<{
  documentId: string | null;
  onCancel: () => void;
  onStarted: (jobId: string) => void;
}>) {
  const [jd, setJd] = useState<JdInput | null>(null);
  const [starting, setStarting] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const state = newJdState(documentId);
  const request = newJdRequest(documentId, jd);

  async function start() {
    if (!request || starting) {
      return;
    }
    setStarting(true);
    setProblem(null);
    try {
      const created = await createJob(request);
      onStarted(created.id);
    } catch {
      // The envelope's message is already user-safe; this is the generic retry.
      setProblem("This analysis could not be started. Please try again.");
      setStarting(false);
    }
  }

  return (
    <section
      aria-label="New job description"
      className="rounded-2xl border border-(--ink) bg-white/70 p-6"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-lg font-semibold text-(--ink)">
          Analyse the same resume against another job
        </h2>
        <p className="text-xs text-(--muted)">
          Your document stays in this session — nothing is uploaded again.
        </p>
      </div>

      <div className="mt-4">
        <JdField onJdChange={setJd} />
      </div>

      {state.enabled ? null : <p className="mt-3 text-sm text-(--muted)">{state.reason}</p>}

      {problem ? (
        <p role="alert" className="mt-3 text-sm text-(--bad)">
          {problem}
        </p>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center justify-end gap-3">
        <button
          type="button"
          onClick={onCancel}
          disabled={starting}
          className="rounded-full border border-(--line) px-4 py-2 text-sm font-medium"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={() => void start()}
          disabled={!request || starting}
          title={request ? undefined : "Paste a job description to continue."}
          className="rounded-full bg-(--ink) px-4 py-2 text-sm font-medium text-(--paper) disabled:opacity-40"
        >
          {starting ? "Starting…" : "Analyse this JD"}
        </button>
      </div>
    </section>
  );
}
