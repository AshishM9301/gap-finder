"use client";

import { useState } from "react";

import type { DocumentMetadata } from "@/lib/api/client";
import { buildJobRequest, type JdInput } from "@/lib/api/jobs";
import { formatBytes, shortHash } from "@/lib/format";
import { EndSession } from "./end-session";
import { JdField } from "./jd-field";
import { UploadZone } from "./upload-zone";

export function UploadWorkbench() {
  const [documents, setDocuments] = useState<DocumentMetadata[]>([]);
  const [jd, setJd] = useState<JdInput | null>(null);
  const [ended, setEnded] = useState(false);

  const resume = documents.at(-1) ?? null;
  const jobRequest = buildJobRequest(resume?.id ?? null, jd);

  function reset() {
    setDocuments([]);
    setJd(null);
    setEnded(false);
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
      <UploadZone
        kind="resume"
        title="1 · Your document"
        hint="The resume or CV you want analysed"
        uploaded={resume}
        onUploaded={(document) =>
          setDocuments((current) =>
            current.some((existing) => existing.id === document.id)
              ? current.map((existing) => (existing.id === document.id ? document : existing))
              : [...current, document],
          )
        }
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
          <p className="mt-3 text-xs text-(--muted)">
            Every document in the session is deleted together when you leave.
          </p>
        </section>
      ) : null}

      <JdField onJdChange={setJd} />

      <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
              3 · Analyse
            </h2>
            <p className="mt-1 text-sm text-(--muted)">
              {jobRequest
                ? "Job request ready — analysis is not wired yet."
                : "Add a document and a job description first."}
            </p>
          </div>
          <button
            type="button"
            disabled
            title="The jobs endpoint arrives with the analysis pipeline."
            className="rounded-full bg-(--pill) px-4 py-2 text-sm font-medium text-(--muted)"
          >
            Analyse (coming soon)
          </button>
        </div>
        {jobRequest ? (
          <p className="mt-3 text-xs text-(--muted)">
            Request shape: resume document +{" "}
            {jd?.mode === "text" ? "pasted job description" : "uploaded job description file"}.
          </p>
        ) : null}
      </section>

      <div className="flex flex-wrap items-center justify-between gap-4 border-t border-(--line) pt-6">
        <p className="text-sm text-(--muted)">
          You can delete everything now instead of closing the tab.
        </p>
        <EndSession onEnded={() => setEnded(true)} />
      </div>
    </div>
  );
}
