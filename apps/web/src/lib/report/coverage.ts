import type { JobReport } from "@/lib/api/client";

/**
 * What the report can and cannot say (T-048).
 *
 * The score is computed over the requirements the catalogue could **resolve**. A requirement or a
 * resume skill it cannot name is a question about **our** 350-skill catalogue, not a verdict about
 * the person — so it is never a gap and never an "extra", and it must never be invisible. These are
 * the sentences that say so; the components render them and the tests assert them.
 */

export interface CoverageLine {
  count: number;
  /** The plain sentence the page shows. */
  line: string;
  /** The names, so the user can see exactly what we could not place. */
  items: string[];
}

export interface UnreadNote {
  /** A plain sentence: how much was not read, and the chain's own sentence naming what it was. */
  line: string;
  /** The chain's `document_unread:` sentences, verbatim — the page never re-words them (T-072). */
  kinds: string[];
  /** Characters the chain did not read, from its machine-readable line. */
  droppedChars: number | null;
  /** Which document the chain was reading, taken from its own sentence. */
  document: "your resume" | "the job description" | "the document";
}

export interface CoverageNotes {
  /** The score's own denominator, in words. */
  denominator: string;
  /** Resume skills the catalogue could not name. */
  resume: CoverageLine | null;
  /** Job-description requirements the catalogue could not name. */
  job: CoverageLine | null;
  /** Claims the CV chain could not evidence (they are not in the report). */
  resumeExclusions: CoverageLine | null;
  /** Claims the JD chain could not evidence (they are not counted as requirements). */
  jobExclusions: CoverageLine | null;
  /** What the analysis did not read (T-072) — a different fact from an exclusion. */
  unread: UnreadNote[];
}

const RESUME_KINDS = ["skills", "roles", "education", "certifications"];

function plural(count: number, one: string, many: string): string {
  return count === 1 ? one : many;
}

/** The chains' exclusions, split by side: the JD chain writes "from job …" (T-050). */
export function splitExclusions(report: JobReport): { resume: string[]; job: string[] } {
  const resume: string[] = [];
  const job: string[] = [];
  for (const warning of report.warnings ?? []) {
    const match = /^Excluded '(.+)' from ([^:]+):/.exec(warning);
    if (!match) {
      continue;
    }
    const [, label, kind] = match;
    if (kind.startsWith("job")) {
      job.push(label);
    } else if (RESUME_KINDS.includes(kind)) {
      resume.push(label);
    }
  }
  return { resume, job };
}

function exclusionLine(count: number, where: string): string {
  return `We could not support ${count} ${plural(count, "claim", "claims")} in ${where}, so ${plural(count, "it is", "they are")} not in the report.`;
}

/**
 * The chain's truncation warnings (T-063), kept apart from the exclusions (T-072).
 *
 * `document_truncated:<n>` says how much was not read; `document_unread:…` says what kind of thing
 * it was, in the chain's own words. Each amount starts a note, so a CV and a JD that were both cut
 * cannot be folded into one sentence about one document.
 */
export function unreadNotes(report: JobReport): UnreadNote[] {
  const found: { amount: number | null; kinds: string[] }[] = [];
  for (const warning of report.warnings ?? []) {
    const truncated = /^document_truncated:(\d+)$/.exec(warning);
    if (truncated) {
      found.push({ amount: Number(truncated[1]), kinds: [] });
      continue;
    }
    const unread = /^document_unread:(.+)$/.exec(warning);
    if (!unread) {
      continue;
    }
    const current = found[found.length - 1];
    if (current) {
      current.kinds.push(unread[1]);
    } else {
      found.push({ amount: null, kinds: [unread[1]] });
    }
  }

  return found.map(({ amount, kinds }) => {
    const both = kinds.join(" ");
    const document: UnreadNote["document"] = /your resume|\bresume\b/.test(both)
      ? "your resume"
      : /job description/.test(both)
        ? "the job description"
        : "the document";
    const line =
      amount === null
        ? `We did not read part of ${document}: ${both}`
        : kinds.length === 0
          ? `We did not read ${amount} characters of ${document}.`
          : `We did not read ${amount} characters of ${document}: ${both}`;
    return { line, kinds, droppedChars: amount, document };
  });
}

export function coverageNotes(report: JobReport): CoverageNotes {
  const matched = report.matched.length;
  const resolvable = matched + report.missing.length;
  const denominator =
    resolvable === 0
      ? "No requirement in this job description could be matched against our catalogue."
      : `Scored ${matched} of the ${resolvable} ${plural(resolvable, "requirement", "requirements")} we could resolve.`;

  const unmapped = report.unmapped ?? [];
  const profileSkills = unmapped.filter((entry) => entry.side === "profile");
  const jobRequirements = unmapped.filter((entry) => entry.side === "requirement");
  const catalogue = report.catalogue_rows ? ` of ${report.catalogue_rows} skills` : "";

  const { resume: resumeExcluded, job: jobExcluded } = splitExclusions(report);

  return {
    denominator,
    resume:
      profileSkills.length === 0
        ? null
        : {
            count: profileSkills.length,
            line: `${profileSkills.length} ${plural(profileSkills.length, "skill", "skills")} in your resume ${plural(profileSkills.length, "is", "are")} outside our catalogue${catalogue} — we can't score ${plural(profileSkills.length, "it", "them")}.`,
            items: profileSkills.map((entry) => entry.text),
          },
    job:
      jobRequirements.length === 0
        ? null
        : {
            count: jobRequirements.length,
            line: `${jobRequirements.length} ${plural(jobRequirements.length, "requirement", "requirements")} in this job description ${plural(jobRequirements.length, "is", "are")} outside our catalogue — ${plural(jobRequirements.length, "it is", "they are")} not counted as ${plural(jobRequirements.length, "a gap", "gaps")}.`,
            items: jobRequirements.map((entry) => entry.text),
          },
    resumeExclusions:
      resumeExcluded.length === 0
        ? null
        : {
            count: resumeExcluded.length,
            line: exclusionLine(resumeExcluded.length, "your resume"),
            items: resumeExcluded,
          },
    jobExclusions:
      jobExcluded.length === 0
        ? null
        : {
            count: jobExcluded.length,
            line: exclusionLine(jobExcluded.length, "this job description"),
            items: jobExcluded,
          },
    unread: unreadNotes(report),
  };
}
