import type { JobRequest } from "@/lib/api/client";
import { buildJobRequest, type JdInput } from "../api/jobs.ts";

/**
 * "New JD" (T-046): the same resume against another job description.
 *
 * The whole point is that the document is **already in the session** — so the request is the same
 * one the wizard builds (`buildJobRequest`), with the same trim, the same blank-text rule and the
 * same `jd_text` / `jd_document_id` split. It never touches `uploadDocument`: a second upload would
 * be a second copy of the user's CV on disk, and the privacy promise says one session, one set of
 * files.
 */

export interface NewJdState {
  enabled: boolean;
  reason: string | null;
}

/** The page can only reuse a resume it knows about: the report's job state names it. */
export function newJdState(documentId: string | null | undefined): NewJdState {
  if (!documentId) {
    return {
      enabled: false,
      reason: "This analysis does not name the resume it used, so it cannot be re-run.",
    };
  }
  return { enabled: true, reason: null };
}

/** The request for a second analysis of the same resume, or null until a JD is usable. */
export function newJdRequest(
  documentId: string | null | undefined,
  jd: JdInput | null,
): JobRequest | null {
  if (!documentId) {
    return null;
  }
  return buildJobRequest(documentId, jd);
}
