import type { JobRequest } from "./client";

export type JdInput =
  | { mode: "text"; text: string }
  | { mode: "file"; documentId: string };

/**
 * One shape for both JD paths. Returns null until both a resume and a JD exist.
 * Pasted text and an uploaded JD file produce the same `JobRequest` contract.
 */
export function buildJobRequest(
  resumeDocumentId: string | null,
  jd: JdInput | null,
): JobRequest | null {
  if (!resumeDocumentId || !jd) {
    return null;
  }

  if (jd.mode === "text") {
    const text = jd.text.trim();
    return text ? { document_id: resumeDocumentId, jd_text: text } : null;
  }

  return { document_id: resumeDocumentId, jd_document_id: jd.documentId };
}
