import assert from "node:assert/strict";
import test from "node:test";

import type { JobEvent, JobReport } from "@/lib/api/client";

import { downloadPath } from "../api/client.ts";
import { coverageNotes, splitExclusions } from "./coverage.ts";
import {
  analyseState,
  applyEvent,
  applyEvents,
  bandLabel,
  certRows,
  confidenceState,
  dateStatus,
  factorRows,
  gapRows,
  initialProgress,
  jobPhase,
  judgementView,
  matchedRows,
  planRows,
  reportCounts,
  reportHeartbeat,
  scoreLabel,
} from "./view.ts";

const REPORT: JobReport = {
  job_id: "job-1",
  score: 72.5,
  band: "moderate",
  factors: {
    required_coverage: 0.5,
    nice_to_have: 1,
    experience_fit: 0.5,
    cert_gate: 1,
    experience_delta: 1,
    seniority_delta: 0,
  },
  matched: [
    {
      skill: "python",
      requirement: "Python",
      jd_evidence: "Python is required.",
      doc_evidence: "Python engineer with five years.",
    },
  ],
  missing: [
    {
      skill: "kubernetes",
      requirement: "Kubernetes",
      importance: 0.9,
      required: true,
      jd_evidence: "Kubernetes is required.",
      doc_evidence: null,
      courses: [
        {
          name: "Kubernetes Basics",
          provider: "Coursera",
          url: "https://example.test/k8s",
          hours: 10,
          price_usd: 0,
          free: true,
        },
      ],
      certs: [],
    },
    {
      skill: "rust",
      requirement: "Rust",
      importance: 0.75,
      required: false,
      jd_evidence: "Rust is a plus.",
      doc_evidence: null,
      courses: [],
      certs: [],
    },
  ],
  excess: [{ skill: "redis" }],
  certs_required: [
    {
      name: "AWS Certified Solutions Architect",
      issuer: "Amazon Web Services",
      required: true,
      held: true,
      evidence: "AWS Certified Solutions Architect is required.",
      held_evidence: "AWS Certified Solutions Architect.",
    },
  ],
  certs_missing: [],
  learning_plan: [
    { step: 1, skill: "kubernetes", prereqs: [], est_hours: 10, free: true },
    { step: 2, skill: "rust", prereqs: [], est_hours: 0, free: false },
  ],
  tips: ["Learn Kubernetes."],
  fit_summary: "A moderate read.",
  low_confidence: false,
  failed_checks: [],
  models: { manager: "m", worker: "w" },
  created_at: "2026-01-01T00:00:00+00:00",
};

function event(seq: number, step: string, status: JobEvent["status"] = "ok"): JobEvent {
  return { job_id: "job-1", seq, step, status, message: `${step} ${status}`, payload: {} };
}

test("the Analyse button is enabled only with a resume and a JD, and says why", () => {
  assert.deepEqual(analyseState(false, false), {
    enabled: false,
    reason: "Upload a document to continue.",
  });
  assert.deepEqual(analyseState(true, false), {
    enabled: false,
    reason: "Add a job description to continue.",
  });
  assert.deepEqual(analyseState(true, true), { enabled: true, reason: null });
});

test("the score is the number, the band is the word", () => {
  assert.equal(scoreLabel(REPORT), "72.5");
  assert.equal(bandLabel("moderate"), "Moderate fit");
  assert.equal(bandLabel("strong"), "Strong fit");
  assert.equal(bandLabel("weak"), "Weak fit");
});

test("the factors are the payload's, not recomputed on the page", () => {
  const rows = factorRows(REPORT.factors);
  const byLabel = Object.fromEntries(rows.map((row) => [row.label, row.value]));

  assert.equal(byLabel["Required coverage"], "50%");
  assert.equal(byLabel["Nice to have"], "100%");
  assert.equal(byLabel["Experience fit"], "50%");
  assert.equal(byLabel["Certificate gate"], "met");
  assert.equal(byLabel["Experience delta"], "+1");
  assert.equal(byLabel["Seniority delta"], "0");
});

test("an unread title is a limitation, not a level claimed about the candidate", () => {
  const note =
    "We could not read your title, so the score does not give you the benefit of the doubt.";
  const rows = factorRows(
    { ...REPORT.factors, seniority_delta: 1, seniority_unread: true },
    note,
  );

  const seniority = rows.find((row) => row.label === "Seniority delta");
  const experience = rows.find((row) => row.label === "Experience fit");
  assert.equal(rows.length, 6);
  assert.equal(seniority?.value, "not read");
  assert.equal(seniority?.detail, note);
  // The other half of experience_fit came from the same blind spot (R1).
  assert.match(experience?.detail ?? "", /title we could not read/);
});

test("a report whose title was read keeps the same six rows and wording", () => {
  const rows = factorRows(REPORT.factors);
  const seniority = rows.find((row) => row.label === "Seniority delta");
  const experience = rows.find((row) => row.label === "Experience fit");

  assert.equal(rows.length, 6);
  assert.equal(seniority?.value, "0");
  assert.equal(
    seniority?.detail,
    "The title ladder: +1 under the job's level, -1 over it.",
  );
  assert.equal(
    experience?.detail,
    "1 when the years and level meet the job; shortfalls cost half each.",
  );
});

test("the matched / missing / excess counts come from the payload", () => {
  assert.deepEqual(reportCounts(REPORT), { matched: 1, missing: 2, excess: 1 });
});

test("the gaps are the payload's order, with their evidence", () => {
  const gaps = gapRows(REPORT);

  assert.deepEqual(
    gaps.map((gap) => gap.skill),
    ["kubernetes", "rust"],
  );
  assert.equal(gaps[0].jdEvidence, "Kubernetes is required.");
  assert.equal(gaps[0].docEvidence, null);
  assert.equal(gaps[0].noCourse, false);
  assert.equal(gaps[1].noCourse, true);
});

test("a matched skill carries the JD quote and the document quote", () => {
  const [row] = matchedRows(REPORT);

  assert.equal(row.skill, "python");
  assert.equal(row.jdEvidence, "Python is required.");
  assert.equal(row.docEvidence, "Python engineer with five years.");
});

test("a judged match says how strongly it is supported, with the document's own span", () => {
  const report: JobReport = {
    ...REPORT,
    judgements: [
      {
        skill: "python",
        strength: "evidenced",
        trigger: "employer",
        doc_evidence: "I built Python services at Acme.",
      },
      {
        skill: "rust",
        strength: "mentioned",
        trigger: "title",
        doc_evidence: "Rust Engineer Conference — attendee.",
      },
    ],
  };
  const view = judgementView(report);

  assert.equal(view.rows.length, 2);
  assert.equal(view.rows[0].skill, "python");
  assert.equal(view.rows[0].strength, "evidenced");
  assert.match(view.rows[0].support, /describes using it/);
  assert.equal(view.rows[0].docEvidence, "I built Python services at Acme.");
  assert.equal(view.rows[0].hint, "my employer");

  // A "mentioned" match must not read like a proven one.
  assert.equal(view.rows[1].strength, "mentioned");
  assert.match(view.rows[1].support, /only names it/);
  assert.doesNotMatch(view.rows[1].support, /describes using it/);
  assert.equal(view.rows[1].docEvidence, "Rust Engineer Conference — attendee.");
  assert.equal(view.rows[1].hint, "a title word");
  assert.equal(view.mentionedCount, 1);
});

test("a negated claim is not a match, and the reason is read from the chain's warning", () => {
  const report: JobReport = {
    ...REPORT,
    // Even a payload that still lists the denied skill must not present it as a match.
    matched: [
      ...REPORT.matched,
      { skill: "terraform", jd_evidence: "Terraform.", doc_evidence: null },
    ],
    judgements: [
      {
        skill: "terraform",
        strength: "negated",
        trigger: "negation",
        doc_evidence: "I have never used Terraform.",
      },
    ],
    warnings: [
      "Excluded 'Terraform' from skills: the sentence around it denies it (negation).",
    ],
  };
  const view = judgementView(report);

  assert.deepEqual(view.rows, []);
  assert.equal(view.mentionedCount, 0);
  assert.deepEqual(matchedRows(report).map((row) => row.skill), ["python"]);

  // The reachable source is the warning, not the judgements (the ai drops a denial before it can
  // match). The reason and its plain-language gloss survive the parser.
  const [entry] = splitExclusions(report).resume;
  assert.equal(entry.label, "Terraform");
  assert.equal(entry.reason, "the sentence around it denies it (negation).");
  assert.equal(entry.hint, "never used");
  assert.equal(entry.denied, true);
});

test("a claim the document refuted is not called 'could not support' — the reason is shown", () => {
  const report: JobReport = {
    ...REPORT,
    warnings: [
      "Excluded 'Terraform' from skills: the sentence around it denies it (negation).",
      "Excluded 'Application Developer' from skills: its claim is not supported by the quote it cited.",
    ],
  };
  const notes = coverageNotes(report);

  assert.equal(notes.resumeDenials?.count, 1);
  assert.match(notes.resumeDenials!.line, /rule out/);
  assert.doesNotMatch(notes.resumeDenials!.line, /could not support/);
  assert.deepEqual(notes.resumeDenials!.items, ["Terraform"]);
  assert.deepEqual(notes.resumeDenials!.reasons, [
    "the sentence around it denies it (negation) — never used",
  ]);

  // A genuinely unsupported claim keeps the old wording, kept apart from the denial.
  assert.equal(notes.resumeExclusions?.count, 1);
  assert.deepEqual(notes.resumeExclusions!.items, ["Application Developer"]);
  assert.match(notes.resumeExclusions!.line, /could not support/);
});

test("a report with no judgements has no verdicts and no reserved space", () => {
  const view = judgementView(REPORT);

  assert.deepEqual(view.rows, []);
  assert.equal(view.mentionedCount, 0);
  assert.deepEqual(matchedRows(REPORT).map((row) => row.skill), ["python"]);
});

test("the plan keeps its order and its hours; a gap with no course is honest", () => {
  const steps = planRows(REPORT);

  assert.deepEqual(
    steps.map((step) => step.skill),
    ["kubernetes", "rust"],
  );
  assert.equal(steps[0].hoursLabel, "10 h");
  assert.equal(steps[0].costLabel, "free");
  assert.equal(steps[0].noCourse, false);
  assert.equal(steps[1].hoursLabel, "no estimate");
  assert.equal(steps[1].noCourse, true);
});

test("a held certification without a date in the CV says so", () => {
  const [cert] = certRows(REPORT);
  assert.equal(cert.dateStatus, "no date in your CV");

  assert.equal(
    dateStatus({ ...REPORT.certs_required[0], held_evidence: "certified in 2024" }),
    "dated",
  );
  assert.equal(
    dateStatus({ ...REPORT.certs_required[0], held: false }),
    "not held",
  );
});

test("the low-confidence badge appears only when the gate failed", () => {
  assert.deepEqual(confidenceState(REPORT), { visible: false, checks: [] });

  const doubtful = {
    ...REPORT,
    low_confidence: true,
    failed_checks: ["freshness"],
  };
  assert.deepEqual(confidenceState(doubtful), {
    visible: true,
    checks: ["freshness"],
  });
});

test("the progress folds events in order and never renders one twice", () => {
  const state = initialProgress();
  const next = applyEvents(state, [
    event(1, "starting", "started"),
    event(2, "parsed-text"),
    event(2, "parsed-text"),
    event(3, "extract_profile"),
  ]);

  assert.deepEqual(
    next.steps.map((step) => step.seq),
    [1, 2, 3],
  );
  assert.equal(next.steps[2].step, "extract_profile");
});

test("a reconnect replays from the last seq and the page ignores it", () => {
  const state = applyEvents(initialProgress(), [event(1, "starting"), event(2, "parsed-text")]);
  const resumed = applyEvent(state, event(2, "parsed-text"));

  assert.equal(resumed, state);
});

test("the terminal event closes the progress at 100", () => {
  const state = applyEvents(initialProgress(), [
    event(1, "starting", "started"),
    event(2, "report"),
    { ...event(3, "done"), payload: { progress_pct: 100 } },
  ]);

  assert.equal(state.phase, "done");
  assert.equal(state.percent, 100);
});

test("a failed event is a failed phase", () => {
  const state = applyEvent(initialProgress(), {
    ...event(1, "failed"),
    status: "failed",
    payload: { reason: "The analysis failed." },
  });

  assert.equal(state.phase, "failed");
  assert.equal(jobPhase("failed"), "failed");
  assert.equal(jobPhase(undefined), "empty");
});

test("the arrival time is the caller's clock, and the default is zero", () => {
  const stamped = applyEvent(initialProgress(), event(1, "parsed-text"), 1_700_000);
  const anonymous = applyEvent(initialProgress(), event(1, "parsed-text"));

  assert.equal(stamped.steps[0].at, 1_700_000);
  assert.equal(anonymous.steps[0].at, 0);
});

test("the report view keeps the session alive, so a reader is not swept out of it", () => {
  // AD-014: the analysis/report view is activity, exactly like the wizard's step 3.
  for (const phase of ["queued", "running", "done", "failed", "cancelled"] as const) {
    assert.equal(reportHeartbeat(phase).keepAlive, true, phase);
  }
  assert.equal(reportHeartbeat("empty").keepAlive, false);
});

test("the two download buttons point at the api's formats", () => {
  assert.equal(downloadPath("job-1", "md"), "/api/v1/jobs/job-1/download?format=md");
  assert.equal(downloadPath("job-1", "json"), "/api/v1/jobs/job-1/download?format=json");
  assert.equal(
    downloadPath("job/1", "json"),
    "/api/v1/jobs/job%2F1/download?format=json",
  );
});

test("the page shows only the payload: a marker outside it never reaches the view", () => {
  const marker = "RESUME-SECRET-MARKER";
  const rendered = JSON.stringify({
    score: scoreLabel(REPORT),
    counts: reportCounts(REPORT),
    gaps: gapRows(REPORT),
    plan: planRows(REPORT),
    certs: certRows(REPORT),
    tips: REPORT.tips,
    fit: REPORT.fit_summary,
  });

  assert.equal(rendered.includes(marker), false);
});
