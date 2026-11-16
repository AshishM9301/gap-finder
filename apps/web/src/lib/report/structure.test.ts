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
