import type {
  JobEvent,
  JobReport,
  JobStatusValue,
  ReportCertification,
  ReportFactors,
  ReportMissing,
  ReportPlanStep,
} from "@/lib/api/client";

/**
 * The report's pure view model. The components render these values; the tests assert them.
 * Nothing here fetches, and nothing invents data the payload does not carry.
 */

export interface AnalyseState {
  enabled: boolean;
  reason: string | null;
}

/** The wizard's Analyse button: both inputs must exist, and the reason is shown when they do not. */
export function analyseState(hasResume: boolean, hasJd: boolean): AnalyseState {
  if (!hasResume) {
    return { enabled: false, reason: "Upload a document to continue." };
  }
  if (!hasJd) {
    return { enabled: false, reason: "Add a job description to continue." };
  }
  return { enabled: true, reason: null };
}

export function bandLabel(band: JobReport["band"]): string {
  if (band === "strong") return "Strong fit";
  if (band === "moderate") return "Moderate fit";
  return "Weak fit";
}

export function scoreLabel(report: JobReport): string {
  return report.score.toFixed(1);
}

function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function signed(value: number): string {
  return value > 0 ? `+${value}` : `${value}`;
}

export interface FactorRow {
  label: string;
  value: string;
  detail: string;
}

/**
 * The six stored factors, in the order the contract documents them. `seniorityNote` is the payload's
 * own sentence for an input that could not be read (T-080): when it is present the seniority row
 * says "not read" instead of presenting the worst-case +1 as a fact about the candidate.
 */
export function factorRows(
  factors: ReportFactors,
  seniorityNote?: string | null,
): FactorRow[] {
  const seniorityUnread = factors.seniority_unread === true || Boolean(seniorityNote);
  return [
    {
      label: "Required coverage",
      value: percent(factors.required_coverage),
      detail: "Of the required skills the catalogue could resolve.",
    },
    {
      label: "Nice to have",
      value: percent(factors.nice_to_have),
      detail: "Of the preferred skills the catalogue could resolve.",
    },
    {
      label: "Experience fit",
      value: percent(factors.experience_fit),
      // T-080 R1: the missing half came from an input we could not read. The narrative is told the
      // same thing; the static row must not leave the user to infer a shortfall that was never read.
      detail: seniorityUnread
        ? "Half of this comes from the title we could not read — see the seniority row."
        : "1 when the years and level meet the job; shortfalls cost half each.",
    },
    {
      label: "Certificate gate",
      value: factors.cert_gate === 1 ? "met" : "missing",
      detail: "Every required certification is held, or the gate closes.",
    },
    {
      label: "Experience delta",
      value: signed(factors.experience_delta),
      detail: "Years required minus years evidenced, clamped to -1..+1.",
    },
    {
      label: "Seniority delta",
      value: seniorityUnread ? "not read" : signed(factors.seniority_delta),
      detail:
        seniorityNote ??
        (seniorityUnread
          ? "We could not read your title."
          : "The title ladder: +1 under the job's level, -1 over it."),
    },
  ];
}

export interface ReportCounts {
  matched: number;
  missing: number;
  excess: number;
}

export function reportCounts(report: JobReport): ReportCounts {
  return {
    matched: report.matched.length,
    missing: report.missing.length,
    excess: report.excess.length,
  };
}

export interface MatchedRow {
  skill: string;
  requirement: string;
  jdEvidence: string;
  docEvidence: string | null;
}

/** The skills the candidate already has — both quotes are in the payload. */
export function matchedRows(report: JobReport): MatchedRow[] {
  // A negated judgement is a denial, never a match. The ai excludes it before it reaches the
  // payload; filtering here too means an older or hand-built report cannot present it as one.
  const denied = new Set(
    (report.judgements ?? [])
      .filter((entry) => entry.strength === "negated")
      .map((entry) => entry.skill),
  );
  return report.matched
    .filter((row) => !denied.has(row.skill))
    .map((row) => ({
      skill: row.skill,
      requirement: row.requirement ?? row.skill,
      jdEvidence: row.jd_evidence,
      docEvidence: row.doc_evidence,
    }));
}

/** How strongly a judged match is supported — the payload's two kept verdicts. */
export type JudgedStrength = "evidenced" | "mentioned";

export interface JudgedRow {
  skill: string;
  strength: JudgedStrength;
  /** The page's own sentence, so a "mentioned" match never reads like a proven one. */
  support: string;
  /** The rule that made the span ambiguous, in the payload's words. */
  trigger: string;
  /** A plain gloss of the trigger: "never used", "my employer", a title word. */
  hint: string;
  /** The document's own span — the reader checks the verdict against it. */
  docEvidence: string;
}

export interface JudgementView {
  rows: JudgedRow[];
  /** How many judged matches were only mentioned — shown where the score is stated. */
  mentionedCount: number;
}

const TRIGGER_HINTS: Record<string, string> = {
  negation: "never used",
  employer: "my employer",
  title: "a title word",
};

/** The rule that made a span ambiguous, in plain words — shared with the exclusion view. */
export function triggerHint(trigger: string): string {
  return TRIGGER_HINTS[trigger] ?? trigger;
}

function supportSentence(strength: JudgedStrength): string {
  return strength === "evidenced"
    ? "Evidenced — your document describes using it."
    : "Mentioned — your document only names it; this does not prove you used it.";
}

/**
 * The verdicts on the spans a rule could not read. An ordinary match has no judgement and is not
 * invented here. A negated claim is never a match; the ai drops it before it can be matched, and
 * the reason it was dropped is in `warnings`, which the coverage view renders. No dead list here.
 */
export function judgementView(report: JobReport): JudgementView {
  const rows: JudgedRow[] = [];
  for (const entry of report.judgements ?? []) {
    if (entry.strength === "negated") {
      continue;
    }
    rows.push({
      skill: entry.skill,
      strength: entry.strength,
      support: supportSentence(entry.strength),
      trigger: entry.trigger,
      hint: triggerHint(entry.trigger),
      docEvidence: entry.doc_evidence,
    });
  }
  return {
    rows,
    mentionedCount: rows.filter((row) => row.strength === "mentioned").length,
  };
}

export interface GapRow {
  skill: string;
  requirement: string;
  required: boolean;
  importance: string;
  jdEvidence: string;
  docEvidence: string | null;
  courses: number;
  noCourse: boolean;
}

/** The gaps in the payload's order — the report already sorts them by importance. */
export function gapRows(report: JobReport): GapRow[] {
  return report.missing.map((gap: ReportMissing) => ({
    skill: gap.skill,
    requirement: gap.requirement ?? gap.skill,
    required: gap.required,
    importance: gap.importance.toFixed(2),
    jdEvidence: gap.jd_evidence,
    docEvidence: gap.doc_evidence,
    courses: gap.courses.length,
    noCourse: gap.courses.length === 0,
  }));
}

export interface PlanRow extends ReportPlanStep {
  courses: number;
  hoursLabel: string;
  costLabel: string;
  noCourse: boolean;
}

/** The learning plan in the payload's order — never re-sorted on the page. */
export function planRows(report: JobReport): PlanRow[] {
  return report.learning_plan.map((step) => {
    const gap = report.missing.find((entry) => entry.skill === step.skill);
    const courses = gap?.courses ?? [];
    const cost = courses.reduce((total, course) => total + course.price_usd, 0);
    return {
      ...step,
      courses: courses.length,
      hoursLabel: step.est_hours > 0 ? `${step.est_hours} h` : "no estimate",
      costLabel: cost === 0 ? "free" : `$${cost.toFixed(0)}`,
      noCourse: courses.length === 0,
    };
  });
}

export type DateStatus = "not held" | "dated" | "no date in your CV";

const YEAR = /\b(?:19|20)\d{2}\b/;

/** A held certification must show whether the CV's own span carries a date. */
export function dateStatus(cert: ReportCertification): DateStatus {
  if (!cert.held) {
    return "not held";
  }
  return YEAR.test(cert.held_evidence ?? "") ? "dated" : "no date in your CV";
}

export interface CertRow {
  name: string;
  issuer: string;
  requirement: "required" | "preferred";
  held: boolean;
  dateStatus: DateStatus;
  jdEvidence: string;
  cvEvidence: string | null;
}

export function certRows(report: JobReport): CertRow[] {
  return report.certs_required.map((cert) => ({
    name: cert.name,
    issuer: cert.issuer ?? "issuer not in the catalogue",
    requirement: cert.required ? "required" : "preferred",
    held: cert.held,
    dateStatus: dateStatus(cert),
    jdEvidence: cert.evidence,
    cvEvidence: cert.held_evidence ?? null,
  }));
}

export interface ConfidenceState {
  visible: boolean;
  checks: string[];
}

/** The badge and the failed check names — nothing when the gate passed. */
export function confidenceState(report: JobReport): ConfidenceState {
  return {
    visible: report.low_confidence,
    checks: report.low_confidence ? [...report.failed_checks] : [],
  };
}

export type JobPhase = "empty" | JobStatusValue;

export function jobPhase(status: JobStatusValue | null | undefined): JobPhase {
  return status ?? "empty";
}

export interface ReportHeartbeat {
  keepAlive: boolean;
  reason: string;
}

/**
 * The report view is **activity** (`AD-014`): while a job is open — running or finished — the page
 * keeps the session alive, so a reader is never swept out of the report they are reading. The
 * wizard's analysis step does the same; both call `useSessionHeartbeat`.
 */
export function reportHeartbeat(phase: JobPhase): ReportHeartbeat {
  if (phase === "empty") {
    return { keepAlive: false, reason: "Nothing is open yet." };
  }
  return { keepAlive: true, reason: "The analysis view is activity." };
}

export interface ProgressStep {
  seq: number;
  step: string;
  status: string;
  message: string;
  /** When the browser received the event (the model never reads the clock; T-049). */
  at: number;
}

export interface ProgressState {
  lastSeq: number;
  steps: ProgressStep[];
  percent: number;
  phase: JobPhase;
}

export function initialProgress(): ProgressState {
  return { lastSeq: 0, steps: [], percent: 0, phase: "queued" };
}

/**
 * Fold one SSE event in. Events can replay after a reconnect (the browser sends `Last-Event-ID`
 * and the api replays from there), so anything at or below `lastSeq` is ignored — the page never
 * renders a step twice. `at` is the arrival time the caller stamped; the model never calls the
 * clock itself (T-049).
 */
export function applyEvent(
  state: ProgressState,
  event: JobEvent,
  at: number = 0,
): ProgressState {
  if (event.seq <= state.lastSeq) {
    return state;
  }
  const payloadPercent =
    typeof event.payload?.progress_pct === "number"
      ? event.payload.progress_pct
      : undefined;
  const phase: JobPhase =
    event.step === "done"
      ? "done"
      : event.status === "failed"
        ? "failed"
        : "running";
  return {
    lastSeq: event.seq,
    steps: [
      ...state.steps,
      {
        seq: event.seq,
        step: event.step,
        status: event.status,
        message: event.message,
        at,
      },
    ],
    percent: phase === "done" ? 100 : (payloadPercent ?? state.percent),
    phase,
  };
}

export function applyEvents(
  state: ProgressState,
  events: JobEvent[],
  at: number = 0,
): ProgressState {
  return events.reduce((current, event) => applyEvent(current, event, at), state);
}
