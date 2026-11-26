import assert from "node:assert/strict";
import test from "node:test";

import type { JobReport } from "../api/client.ts";
import { coverageNotes, splitExclusions, unreadNotes } from "./coverage.ts";

function report(overrides: Partial<JobReport> = {}): JobReport {
  return {
    job_id: "job-1",
    score: 72.5,
    band: "moderate",
    factors: {
      required_coverage: 0.5,
      nice_to_have: 1,
      experience_fit: 0.5,
      cert_gate: 1,
      experience_delta: 0,
      seniority_delta: 0,
    },
    matched: [{ skill: "python", requirement: "Python", jd_evidence: "Python.", doc_evidence: "Python." }],
    missing: [
      {
        skill: "kubernetes",
        requirement: "Kubernetes",
        importance: 0.9,
        required: true,
        jd_evidence: "Kubernetes.",
        doc_evidence: null,
        courses: [],
        certs: [],
      },
    ],
    excess: [],
    unmapped: [],
    certs_required: [],
    certs_missing: [],
    learning_plan: [],
    tips: [],
    fit_summary: "A read.",
    warnings: [],
    catalogue_rows: 350,
    low_confidence: false,
    failed_checks: [],
    models: { manager: "m", worker: "w" },
    created_at: "2026-01-01T00:00:00+00:00",
    ...overrides,
  };
}

test("the denominator says what the score was computed over", () => {
  const notes = coverageNotes(report());

  assert.equal(notes.denominator, "Scored 1 of the 2 requirements we could resolve.");
});

test("a report with nothing unmapped and nothing excluded says nothing extra", () => {
  const notes = coverageNotes(report());

  assert.equal(notes.resume, null);
  assert.equal(notes.job, null);
  assert.equal(notes.resumeExclusions, null);
  assert.equal(notes.jobExclusions, null);
});

test("a resume skill the catalogue cannot name is explained, and the catalogue's size is named", () => {
  const notes = coverageNotes(
    report({
      unmapped: [
        { side: "profile", text: "Underwater Origami", evidence: "practised Underwater Origami" },
      ],
    }),
  );

  assert.ok(notes.resume);
  assert.equal(
    notes.resume.line,
    "1 skill in your resume is outside our catalogue of 350 skills — we can't score it.",
  );
  assert.deepEqual(notes.resume.items, ["Underwater Origami"]);
  // It is not an "extra" and it is not a gap: the buckets are untouched.
  assert.equal(notes.job, null);
});

test("a requirement the catalogue cannot name is a question, not a gap", () => {
  const notes = coverageNotes(
    report({
      unmapped: [
        {
          side: "requirement",
          text: "Quantum Basket Weaving",
          evidence: "Experience with Quantum Basket Weaving is required.",
        },
      ],
    }),
  );

  assert.ok(notes.job);
  assert.equal(
    notes.job.line,
    "1 requirement in this job description is outside our catalogue — it is not counted as a gap.",
  );
  assert.deepEqual(notes.job.items, ["Quantum Basket Weaving"]);
});

test("several items read in the plural, and the catalogue size is optional", () => {
  const notes = coverageNotes(
    report({
      catalogue_rows: undefined,
      unmapped: [
        { side: "profile", text: "A", evidence: "A" },
        { side: "profile", text: "B", evidence: "B" },
      ],
    }),
  );

  assert.ok(notes.resume);
  assert.equal(
    notes.resume.line,
    "2 skills in your resume are outside our catalogue — we can't score them.",
  );
});

test("the exclusions are counted and kept apart by side", () => {
  const notes = coverageNotes(
    report({
      warnings: [
        "Excluded 'Application Developer' from skills: its claim is not supported by the quote it cited.",
        "Excluded 'Web Spiders' from roles: its claim is not supported by the quote it cited.",
        "Excluded 'Go' from job requirements: its claim is not supported by the quote it cited.",
        "document_truncated:120",
      ],
    }),
  );

  assert.ok(notes.resumeExclusions);
  assert.equal(
    notes.resumeExclusions.line,
    "We could not support 2 claims in your resume, so they are not in the report.",
  );
  assert.deepEqual(notes.resumeExclusions.items, ["Application Developer", "Web Spiders"]);

  assert.ok(notes.jobExclusions);
  assert.equal(
    notes.jobExclusions.line,
    "We could not support 1 claim in this job description, so it is not in the report.",
  );
});

// --- T-072: the page must say what was not read -----------------------------------------------

test("an unread tail says how much and what, and never mixes with the exclusions", () => {
  const unread = "the end of the section 'Skills' in your resume was not read";
  const notes = coverageNotes(
    report({
      warnings: [
        "Excluded 'Application Developer' from skills: its claim is not supported by the quote it cited.",
        "Excluded 'Web Spiders' from roles: its claim is not supported by the quote it cited.",
        "Excluded 'Go' from job requirements: its claim is not supported by the quote it cited.",
        "document_truncated:1200",
        `document_unread:${unread}`,
      ],
    }),
  );

  assert.equal(notes.unread.length, 1);
  assert.equal(notes.unread[0].droppedChars, 1200);
  assert.equal(notes.unread[0].document, "your resume");
  assert.deepEqual(notes.unread[0].kinds, [unread]);
  assert.match(notes.unread[0].line, /1200/);
  assert.match(notes.unread[0].line, /your resume/);
  assert.ok(notes.unread[0].line.includes(unread), "the chain's own sentence is shown verbatim");

  // The exclusions keep their own count: a truncation is not an unsupported claim.
  assert.ok(notes.resumeExclusions);
  assert.equal(notes.resumeExclusions.count, 2);
  assert.ok(notes.jobExclusions);
  assert.equal(notes.jobExclusions.count, 1);
});

test("a report with no unread warning produces no note", () => {
  const common = coverageNotes(report());
  assert.deepEqual(common.unread, []);

  const excluded = coverageNotes(
    report({ warnings: ["Excluded 'Web Spiders' from roles: its claim is not supported."] }),
  );
  assert.deepEqual(excluded.unread, []);
  assert.ok(excluded.resumeExclusions);
});

test("the note names the document the chain was reading — the job description", () => {
  const kind = "1 whole section of the job description was not read (CERTIFICATIONS)";
  const notes = unreadNotes(
    report({ warnings: ["document_truncated:300", `document_unread:${kind}`] }),
  );

  assert.equal(notes.length, 1);
  assert.equal(notes[0].document, "the job description");
  assert.match(notes[0].line, /300/);
  assert.match(notes[0].line, /the job description/);
  assert.ok(notes[0].line.includes(kind), "the chain's sentence is not re-worded");
});

test("a resume and a job description cut in one report get two separate notes", () => {
  const notes = unreadNotes(
    report({
      warnings: [
        "document_truncated:1200",
        "document_unread:the end of the section 'Skills' in your resume was not read",
        "document_truncated:300",
        "document_unread:1 whole section of the job description was not read (CERTIFICATIONS)",
      ],
    }),
  );

  assert.deepEqual(
    notes.map((note) => note.document),
    ["your resume", "the job description"],
  );
});

test("an empty report (no resolvable requirement) says so rather than dividing by zero", () => {
  const notes = coverageNotes(report({ matched: [], missing: [] }));

  assert.equal(
    notes.denominator,
    "No requirement in this job description could be matched against our catalogue.",
  );
});

test("the warning parser ignores anything that is not an exclusion", () => {
  assert.deepEqual(
    splitExclusions(
      report({
        warnings: [
          "document_truncated:9",
          "document_unread:the end of your resume was not read",
          "odd",
        ],
      }),
    ),
    { resume: [], job: [] },
  );
});
