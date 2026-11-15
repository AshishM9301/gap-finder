"use client";

import { useMutation } from "@tanstack/react-query";
import { useId, useState } from "react";

import { ApiError, uploadDocument, type DocumentKind, type DocumentMetadata } from "@/lib/api/client";
import { formatBytes, shortHash } from "@/lib/format";
import { markSessionActive } from "@/lib/session/active";

interface UploadZoneProps {
  kind: DocumentKind;
  title: string;
  hint: string;
  uploaded: DocumentMetadata | null;
  onUploaded: (document: DocumentMetadata) => void;
}

export function UploadZone({
  kind,
  title,
  hint,
  uploaded,
  onUploaded,
}: Readonly<UploadZoneProps>) {
  const inputId = useId();
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: (file: File) => uploadDocument(file, kind),
    onSuccess: (document) => {
      // The upload is what creates the session; the analyses list may ask from here on.
      markSessionActive();
      setError(null);
      onUploaded(document);
    },
    onError: (cause) => {
      // Never log the file: the envelope message is all we need.
      setError(cause instanceof ApiError ? cause.message : "Upload failed. Please try again.");
    },
  });

  function accept(files: FileList | null) {
    const file = files?.[0];
    if (file) {
      mutation.mutate(file);
    }
  }

  return (
    <section
      data-upload-zone={kind}
      className="rounded-2xl border border-(--line) bg-white/60 p-6"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          {title}
        </h2>
        <span className="text-xs text-(--muted)">{hint}</span>
      </div>

      <div
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          accept(event.dataTransfer.files);
        }}
        className={`mt-4 rounded-xl border border-dashed px-4 py-8 text-center transition ${
          dragging ? "border-(--ok) bg-(--pill)" : "border-(--line)"
        }`}
      >
        <input
          id={inputId}
          type="file"
          className="sr-only"
          accept=".pdf,.docx,.txt,.md,application/pdf,text/plain,text/markdown"
          onChange={(event) => {
            accept(event.target.files);
            event.target.value = "";
          }}
        />

        {mutation.isPending ? (
          <p className="text-sm text-(--muted)">Uploading…</p>
        ) : (
          <>
            <label
              htmlFor={inputId}
              className="cursor-pointer text-sm font-medium text-(--ink) underline decoration-(--line) underline-offset-4"
            >
              Drop a file here, or choose one
            </label>
            <p className="mt-2 text-xs text-(--muted)">
              PDF, DOCX, TXT or MD · max 10 MB · checked from the bytes, not the name.
            </p>
          </>
        )}
      </div>

      {uploaded ? (
        <dl className="mt-4 grid gap-1 text-sm">
          <div className="flex justify-between gap-4">
            <dt className="text-(--muted)">File</dt>
            <dd className="truncate">{uploaded.filename}</dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-(--muted)">Size</dt>
            <dd>{formatBytes(uploaded.size_bytes)}</dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-(--muted)">sha256</dt>
            <dd className="font-mono text-xs">{shortHash(uploaded.sha256)}…</dd>
          </div>
        </dl>
      ) : (
        <p className="mt-4 text-xs text-(--muted)">No file yet.</p>
      )}

      {error ? (
        <p role="alert" className="mt-4 text-sm text-(--bad)">
          {error}
        </p>
      ) : null}
    </section>
  );
}
