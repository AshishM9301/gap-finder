"use client";

import { useState } from "react";

import type { DocumentMetadata } from "@/lib/api/client";
import type { JdInput } from "@/lib/api/jobs";
import { UploadZone } from "./upload-zone";

const MAX_JD_CHARS = 20_000;

export function JdField({
  onJdChange,
}: Readonly<{ onJdChange: (jd: JdInput | null) => void }>) {
  const [mode, setMode] = useState<"text" | "file">("text");
  const [text, setText] = useState("");
  const [file, setFile] = useState<DocumentMetadata | null>(null);

  function changeText(value: string) {
    setText(value);
    onJdChange(value.trim() ? { mode: "text", text: value } : null);
  }

  function changeMode(next: "text" | "file") {
    setMode(next);
    if (next === "text") {
      onJdChange(text.trim() ? { mode: "text", text } : null);
    } else {
      onJdChange(file ? { mode: "file", documentId: file.id } : null);
    }
  }

  function changeFile(document: DocumentMetadata) {
    setFile(document);
    onJdChange({ mode: "file", documentId: document.id });
  }

  return (
    <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          2 · The job description
        </h2>
        <div className="flex gap-2" role="group" aria-label="Job description input mode">
          <button
            type="button"
            aria-pressed={mode === "text"}
            onClick={() => changeMode("text")}
            className={`rounded-full px-3 py-1 text-xs font-medium ${
              mode === "text" ? "bg-(--ink) text-(--paper)" : "bg-(--pill) text-(--ink)"
            }`}
          >
            Paste text
          </button>
          <button
            type="button"
            aria-pressed={mode === "file"}
            onClick={() => changeMode("file")}
            className={`rounded-full px-3 py-1 text-xs font-medium ${
              mode === "file" ? "bg-(--ink) text-(--paper)" : "bg-(--pill) text-(--ink)"
            }`}
          >
            Upload file
          </button>
        </div>
      </div>

      {mode === "text" ? (
        <div className="mt-4">
          <label htmlFor="jd-text" className="sr-only">
            Job description text
          </label>
          <textarea
            id="jd-text"
            value={text}
            maxLength={MAX_JD_CHARS}
            onChange={(event) => changeText(event.target.value)}
            rows={7}
            placeholder="Paste the job description here…"
            className="w-full rounded-xl border border-(--line) bg-(--paper) p-3 text-sm outline-none focus:border-(--ink)"
          />
          <p className="mt-2 text-right text-xs text-(--muted)">
            {text.length.toLocaleString()} / {MAX_JD_CHARS.toLocaleString()}
          </p>
        </div>
      ) : (
        <div className="mt-4">
          <UploadZone
            kind="jd"
            title="Job description file"
            hint="PDF, DOCX, TXT or MD"
            uploaded={file}
            onUploaded={changeFile}
          />
        </div>
      )}
    </section>
  );
}
