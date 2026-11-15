"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { createJob, type DocumentMetadata } from "@/lib/api/client";
import { buildJobRequest, type JdInput } from "@/lib/api/jobs";
import { formatBytes, shortHash } from "@/lib/format";
import { analyseState } from "@/lib/report/view";
import { useSessionHeartbeat } from "@/lib/session/use-session-heartbeat";
import { canAdvance, nextStep, previousStep, type WizardStep } from "@/lib/wizard";
import { EndSession } from "./end-session";
import { JdField } from "./jd-field";
import { UploadZone } from "./upload-zone";

const STEPS = [
  { number: 1, label: "Document" },
  { number: 2, label: "Job description" },
  { number: 3, label: "Analyse" },
] as const;

function Stepper({ step }: Readonly<{ step: WizardStep }>) {
  return (
    <ol className="flex flex-wrap items-center gap-2 text-xs">
      {STEPS.map(({ number, label }) => {
        const active = step === number;
        const done = step > number;
        return (
          <li
            key={number}
            aria-current={active ? "step" : undefined}
            className={`flex items-center gap-2 rounded-full px-3 py-1 ${
              active
                ? "bg-(--ink) text-(--paper)"
                : done
                  ? "bg-(--pill) text-(--ok)"
                  : "bg-(--pill) text-(--muted)"
            }`}
          >
            <span aria-hidden className="font-mono text-[0.7rem]">
              {done ? "✓" : number}
            </span>
            <span className="font-medium uppercase tracking-[0.1em]">{label}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function UploadWorkbench() {
  const router = useRouter();
  const [step, setStep] = useState<WizardStep>(1);
  const [documents, setDocuments] = useState<DocumentMetadata[]>([]);
  const [jd, setJd] = useState<JdInput | null>(null);
  const [ended, setEnded] = useState(false);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  // Step 3 is the analysis view: being there counts as activity (AD-014).
  useSessionHeartbeat({ keepAlive: step === 3 });

  const resume = documents.at(-1) ?? null;
  const canGoNext = canAdvance(step, {
    resumeReady: resume !== null,
    jdReady: jd !== null,
  });
  const jobRequest = buildJobRequest(resume?.id ?? null, jd);
  const analyse = analyseState(resume !== null, jd !== null);

  async function startAnalysis() {
    if (!jobRequest || starting) {
      return;
    }
    setStarting(true);
    setStartError(null);
    try {
      const created = await createJob(jobRequest);
      router.push(`/analysis/${created.id}`);
    } catch {
      // The envelope message is already user-safe; anything else is a generic retry.
      setStartError("The analysis could not be started. Please try again.");
      setStarting(false);
    }
  }

  function reset() {
    setDocuments([]);
    setJd(null);
    setStep(1);
    setEnded(false);
  }

  function addDocument(document: DocumentMetadata) {
    setDocuments((current) =>
      current.some((existing) => existing.id === document.id)
        ? current.map((existing) => (existing.id === document.id ? document : existing))
        : [...current, document],
    );
  }

  if (ended) {
    return (
      <section className="rounded-2xl border border-(--line) bg-white/60 p-8 text-center">
        <h2 className="text-lg font-semibold">Session ended</h2>
        <p className="mt-2 text-sm text-(--muted)">
          Everything was deleted: your files, the job description and any results.
        </p>
        <button
          type="button"
          onClick={reset}
          className="mt-6 rounded-full bg-(--ink) px-4 py-2 text-sm font-medium text-(--paper)"
        >
          Start a new session
        </button>
      </section>
    );
  }

  return (
    <div className="space-y-6">
      <Stepper step={step} />

      {step === 1 ? (
        <div className="space-y-4">
          <UploadZone
            kind="resume"
            title="1 · Your document"
            hint="The resume or CV you want analysed"
            uploaded={resume}
            onUploaded={addDocument}
          />

          {documents.length > 1 ? (
            <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
              <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
                In this session ({documents.length})
              </h2>
              <ul className="mt-3 space-y-1 text-sm">
                {documents.map((document) => (
                  <li key={document.id} className="flex flex-wrap justify-between gap-3">
                    <span className="truncate">{document.filename}</span>
                    <span className="text-(--muted)">
                      {formatBytes(document.size_bytes)} · sha256 {shortHash(document.sha256)}…
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </div>
      ) : null}

      {step === 2 ? <JdField onJdChange={setJd} /> : null}

      {step === 3 ? (
        <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
          <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
            3 · Review
          </h2>
          <dl className="mt-4 grid gap-2 text-sm">
            <div className="flex flex-wrap justify-between gap-3">
              <dt className="text-(--muted)">Document</dt>
              <dd>{resume ? `${resume.filename} (${formatBytes(resume.size_bytes)})` : "none"}</dd>
            </div>
            <div className="flex flex-wrap justify-between gap-3">
              <dt className="text-(--muted)">Job description</dt>
              <dd>
                {jd?.mode === "text"
                  ? `pasted text (${jd.text.trim().length.toLocaleString()} characters)`
                  : jd?.mode === "file"
                    ? "uploaded file"
                    : "none"}
              </dd>
            </div>
          </dl>
          <p className="mt-4 text-sm text-(--muted)">
            {jobRequest ? "Ready to analyse." : analyse.reason}
          </p>
          {startError ? <p className="mt-2 text-sm text-red-700">{startError}</p> : null}
        </section>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-3">
        {step > 1 ? (
          <button
            type="button"
            onClick={() => setStep(previousStep(step))}
            className="rounded-full border border-(--line) px-4 py-2 text-sm font-medium"
          >
            Back
          </button>
        ) : (
          <span />
        )}

        {step < 3 ? (
          <button
            type="button"
            disabled={!canGoNext}
            onClick={() => setStep(nextStep(step))}
            title={
              canGoNext
                ? undefined
                : step === 1
                  ? "Upload a document to continue."
                  : "Add a job description to continue."
            }
            className="rounded-full bg-(--ink) px-4 py-2 text-sm font-medium text-(--paper) disabled:opacity-40"
          >
            Next
          </button>
        ) : (
          <button
            type="button"
            disabled={!analyse.enabled || starting}
            onClick={() => void startAnalysis()}
            title={analyse.reason ?? undefined}
            className="rounded-full bg-(--ink) px-4 py-2 text-sm font-medium text-(--paper) disabled:opacity-40"
          >
            {starting ? "Starting…" : "Analyse"}
          </button>
        )}
      </div>

      {!canGoNext && step < 3 ? (
        <p className="text-xs text-(--muted)">
          {step === 1 ? "Upload a document to continue." : "Add a job description to continue."}
        </p>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-4 border-t border-(--line) pt-6">
        <p className="text-sm text-(--muted)">
          You can delete everything now instead of closing the tab.
        </p>
        <EndSession onEnded={() => setEnded(true)} />
      </div>
    </div>
  );
}
