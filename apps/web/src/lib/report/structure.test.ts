import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { fileURLToPath } from "node:url";

/**
 * The report page's *arrangement* is the contract T-046 fixes: "New JD" is the action for the whole
 * view, at the **top**, where the user looks for it after reading the report — not inside the tabs.
 *
 * The repo has no DOM renderer (the suite is `node --test` over the pure view models), so this test
 * reads the page's source and asserts the render order. That is a real regression guard: moving the
 * button into the tabs, or dropping the list, fails it.
 */

function read(relative: string): string {
  return readFileSync(fileURLToPath(new URL(relative, import.meta.url)), "utf8");
}

const page = read("../../components/report/report-page.tsx");
const panel = read("../../components/report/new-jd-panel.tsx");
const progress = read("../../components/report/progress.tsx");
const skeleton = read("../../components/report/skeleton.tsx");
const tabs = read("../../components/report/report-tabs.tsx");
const scoreHeader = read("../../components/report/score-header.tsx");
const list = read("../../components/previous-analyses.tsx");
const coverageNote = read("../../components/report/coverage-note.tsx");

/** The page builds `body` first and renders it at the end; only the return block is the layout. */
const view = page.slice(page.lastIndexOf("return ("));

test("the report page has a New JD button above the report content and the analyses list", () => {
  const button = view.indexOf("New JD");
  const content = view.indexOf("{body}");
  const list = view.indexOf("<PreviousAnalyses");

  assert.ok(button >= 0, "the button is rendered");
  assert.ok(content > button, "the report content comes after the New JD button");
  assert.ok(list > button, "the analyses list comes after the New JD button");
  assert.ok(list > content, "the list sits below the report content");
});

test("New JD opens the wizard's own JD field, not a second textarea", () => {
  assert.match(view, /<NewJdPanel/);
  assert.match(panel, /import \{ JdField \} from "\.\.\/jd-field"/);
  assert.match(panel, /<JdField/);
});

test("the analyses list is on the report page and the resume comes from the job state", () => {
  assert.match(view, /<PreviousAnalyses currentJobId=\{jobId\}/);
  assert.match(view, /documentId=\{job\?\.document_id \?\? null\}/);
});

test("the report view keeps the session alive (AD-014)", () => {
  assert.match(page, /useSessionHeartbeat\(\{ keepAlive: reportHeartbeat\(phase\)\.keepAlive \}\)/);
});

// --- T-049: the loader tells the truth -------------------------------------------------------

test("the loader and the report share one frame, so nothing jumps when the report arrives", () => {
  assert.match(page, /const REPORT_FRAME = "space-y-6"/);
  const frames = [...page.matchAll(/\{REPORT_FRAME\}/g)].length;

  // The running state, the failure state, the cancelled state and the report itself.
  assert.ok(frames >= 4, `expected the shared frame on every state, found ${frames}`);
  assert.match(page, /<ProgressCard[\s\S]*<ReportSkeleton/);
  assert.match(page, /<ScoreHeader report=\{report\} \/>/);
});

test("a failure keeps the trail and prints the tested step sentence, not job.step", () => {
  const failed = page.slice(page.indexOf('phase === "failed"'), page.indexOf('phase === "cancelled"'));

  assert.match(failed, /<ProgressCard/);
  // The sentence comes from the tested view model (`failureOf`), never from `job.step` — the api
  // sets that to the literal "failed" and the card used to print "It stopped at failed.".
  assert.match(failed, /const failure = failureOf\(progress, phase\)/);
  assert.match(failed, /\{failure \? <p className="mt-2 text-sm text-\(--muted\)">\{failure\.line\}<\/p> : null\}/);
  assert.doesNotMatch(failed, /\{job\.step\}/);
});

test("the skeleton's section names are the real tabs' names", () => {
  const tabLabels = [...tabs.matchAll(/label: "([^"]+)"/g)].map((match) => match[1]).sort();
  const skeletonBlock = skeleton.slice(skeleton.indexOf("const SECTIONS"), skeleton.indexOf("] as const"));
  const sectionLabels = [...skeletonBlock.matchAll(/"([^"]+)"/g)]
    .map((match) => match[1])
    .sort();

  assert.equal(tabLabels.length, 4);
  assert.deepEqual(sectionLabels, tabLabels);
});

test("the pulse lives in the pure module and is worn by the current row only", () => {
  assert.match(progress, /ROW_CLASS\[row\.state\]/);
  // No animation class of its own: the classes come from the tested constants.
  assert.doesNotMatch(progress, /animate-pulse/);
  assert.doesNotMatch(progress, /animate-spin/);
});

test("the bar transitions, shimmers only while a step runs, and is motion-safe", () => {
  assert.match(progress, /BAR_TRANSITION/);
  assert.match(progress, /BAR_SHIMMER/);
  assert.match(progress, /\{running \? <div aria-hidden className=\{BAR_SHIMMER\} \/> : null\}/);
  assert.match(progress, /role="progressbar"/);
  assert.match(progress, /aria-valuenow=\{view\.percent\}/);
});

test("the analyses list shows a skeleton row while it loads, not a word", () => {
  assert.match(list, /motion-safe:animate-pulse/);
  assert.match(list, /sr-only/);
  assert.doesNotMatch(list, /Loading…/);
});

// --- T-072: the page must say what was not read --------------------------------------------------

test("the unread note is rendered under the report, between the score and the tabs", () => {
  const done = page.slice(
    page.indexOf('phase === "done" && report'),
    page.indexOf('phase === "done")'),
  );

  assert.match(done, /<ScoreHeader report=\{report\} \/>/);
  assert.match(done, /<CoverageNote report=\{report\} \/>/);
  assert.match(done, /<ReportTabs report=\{report\} \/>/);
  assert.ok(done.indexOf("<CoverageNote") > done.indexOf("<ScoreHeader"));
  assert.ok(done.indexOf("<CoverageNote") < done.indexOf("<ReportTabs"));
});

test("the unread note is its own quiet section, not an item in the exclusions list", () => {
  assert.match(coverageNote, /aria-label="What was not read"/);
  assert.match(coverageNote, /\{unread\.map\(\(note\) => \(/);
  assert.match(coverageNote, /aria-live="polite"/);

  const unread = coverageNote.indexOf('aria-label="What was not read"');
  const exclusions = coverageNote.indexOf('<ul className="mt-3 space-y-2 text-sm">');
  assert.ok(unread >= 0 && exclusions >= 0);
  assert.ok(unread < exclusions, "it is rendered outside — before — the exclusions list");

  // A document read in full raises no warning, so no space is reserved for the note.
  assert.match(coverageNote, /if \(lines\.length === 0 && unread\.length === 0\) \{/);
});

// --- T-073: "matched" is not the same thing as "evidenced" ----------------------------------------

test("the score header says how many matched skills were only mentioned, and reserves no space", () => {
  assert.match(scoreHeader, /const mentioned = judgementView\(report\)\.mentionedCount/);
  assert.match(scoreHeader, /\{mentioned > 0 \? \(/);
  assert.match(scoreHeader, /only\s+mentioned in your document/);

  const stated = scoreHeader.slice(scoreHeader.indexOf("coverageNotes(report).denominator"));
  assert.ok(stated.indexOf("mentioned") > stated.indexOf("denominator"));
});

test("the score header passes the payload's seniority note to the factor rows", () => {
  assert.match(scoreHeader, /factorRows\(report\.factors, report\.seniority_note\)/);
});

test("the matched list shows the verdict and the document's own span beside a judged match", () => {
  assert.match(tabs, /judgementView\(report\)\.rows\.map\(\(row\) => \[row\.skill, row\]\)/);
  assert.match(tabs, /const verdict = judged\.get\(row\.skill\)/);
  assert.match(tabs, /\{verdict\.support\}/);
  assert.match(tabs, /\{verdict\.docEvidence\}/);
  assert.match(tabs, /\{verdict\.hint\}/);
  // A verdict is only shown when one exists — an ordinary match renders exactly as before.
  assert.match(tabs, /\{verdict \? \(/);
});

test("the exclusions show the chain's own reason, and a denial is not 'could not support'", () => {
  assert.match(coverageNote, /notes\.resumeDenials/);
  assert.match(coverageNote, /notes\.jobDenials/);
  assert.match(coverageNote, /\{note\.reasons\?\.length \? \(/);
  assert.match(coverageNote, /\{note\.reasons\.map\(\(reason\) => \(/);
});
