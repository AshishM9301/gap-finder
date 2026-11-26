"use client";

import { useState } from "react";

import type { JobReport } from "@/lib/api/client";
import { certRows, gapRows, judgementView, matchedRows, planRows } from "@/lib/report/view";
import { Evidence } from "./evidence";

const TABS = [
  { id: "gaps", label: "Gaps" },
  { id: "plan", label: "Learning plan" },
  { id: "certs", label: "Certifications" },
  { id: "tips", label: "Resume tips & Fit" },
] as const;

type TabId = (typeof TABS)[number]["id"];

function Gaps({ report }: Readonly<{ report: JobReport }>) {
  const gaps = gapRows(report);
  const matched = matchedRows(report);
  // T-073: a judged match says how strongly the document supports it, with the span to check.
  const judged = new Map(judgementView(report).rows.map((row) => [row.skill, row]));

  return (
    <div className="space-y-6">
      {gaps.length === 0 ? (
        <p className="text-sm text-(--muted)">No gaps — every requirement was matched.</p>
      ) : (
        <ul className="space-y-4">
          {gaps.map((gap) => {
            const entry = report.missing.find((row) => row.skill === gap.skill);
            return (
              <li
                key={gap.skill}
                className="rounded-2xl border border-(--line) bg-white/60 p-5"
              >
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="text-base font-semibold text-(--ink)">{gap.skill}</h3>
                  <p className="text-xs text-(--muted)">
                    importance {gap.importance} · {gap.required ? "required" : "nice to have"}
                  </p>
                </div>

                {entry && entry.courses.length > 0 ? (
                  <ul className="mt-3 space-y-2">
                    {entry.courses.map((course) => (
                      <li key={`${course.name}-${course.provider}`} className="text-sm">
                        <a
                          className="underline decoration-(--line) underline-offset-4 hover:text-(--ink)"
                          href={course.url}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {course.name}
                        </a>
                        <span className="text-(--muted)">
                          {" "}
                          — {course.provider}, {course.hours} h,{" "}
                          {course.free ? "free" : `$${course.price_usd}`}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-3 text-sm text-(--muted)">
                    No course in the catalogue yet — the gap is real, the help is not here.
                  </p>
                )}

                {entry && entry.certs.length > 0 ? (
                  <p className="mt-2 text-xs text-(--muted)">
                    Certifications: {entry.certs.map((cert) => cert.name).join(", ")}
                  </p>
                ) : null}

                <Evidence jd={gap.jdEvidence} doc={gap.docEvidence} />
              </li>
            );
          })}
        </ul>
      )}

      {matched.length > 0 ? (
        <section className="rounded-2xl border border-(--line) bg-white/60 p-5">
          <h3 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
            Already matched
          </h3>
          <ul className="mt-2 space-y-3">
            {matched.map((row) => {
              const verdict = judged.get(row.skill);
              return (
                <li key={row.skill} className="text-sm">
                  <span className="font-medium text-(--ink)">{row.skill}</span>
                  {verdict ? (
                    <p className="mt-1 text-xs text-(--muted)">
                      <span className="font-medium text-(--ink)">{verdict.support}</span> Your
                      document says &ldquo;{verdict.docEvidence}&rdquo; ({verdict.hint}).
                    </p>
                  ) : null}
                  <Evidence jd={row.jdEvidence} doc={row.docEvidence} />
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

function Plan({ report }: Readonly<{ report: JobReport }>) {
  const steps = planRows(report);

  if (steps.length === 0) {
    return <p className="text-sm text-(--muted)">No learning plan — there are no gaps.</p>;
  }

  return (
    <ol className="space-y-3">
      {steps.map((step) => (
        <li key={step.step} className="rounded-2xl border border-(--line) bg-white/60 p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h3 className="text-sm font-semibold text-(--ink)">
              <span className="mr-2 font-mono text-(--muted)">{step.step}.</span>
              {step.skill}
            </h3>
            <p className="text-xs text-(--muted)">
              {step.hoursLabel} · {step.free ? "free" : step.costLabel}
            </p>
          </div>
          {step.prereqs.length > 0 ? (
            <p className="mt-1 text-xs text-(--muted)">
              Prerequisites: {step.prereqs.join(", ")}
            </p>
          ) : null}
          {step.noCourse ? (
            <p className="mt-2 text-sm text-(--muted)">
              No course in the catalogue yet for this step.
            </p>
          ) : null}
        </li>
      ))}
    </ol>
  );
}

function Certs({ report }: Readonly<{ report: JobReport }>) {
  const certs = certRows(report);

  if (certs.length === 0) {
    return <p className="text-sm text-(--muted)">The job description names no certifications.</p>;
  }

  return (
    <ul className="space-y-3">
      {certs.map((cert) => (
        <li key={cert.name} className="rounded-2xl border border-(--line) bg-white/60 p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h3 className="text-sm font-semibold text-(--ink)">{cert.name}</h3>
            <p className="text-xs text-(--muted)">
              {cert.requirement} · {cert.held ? "held" : "missing"}
            </p>
          </div>
          <p className="mt-1 text-xs text-(--muted)">Issuer: {cert.issuer}</p>
          {cert.held ? (
            <p className="mt-1 text-xs text-(--muted)">
              Date in your CV: {cert.dateStatus === "dated" ? "yes" : "no date in your CV"}
            </p>
          ) : null}
          <Evidence jd={cert.jdEvidence} doc={cert.cvEvidence} />
        </li>
      ))}
    </ul>
  );
}

function Tips({ report }: Readonly<{ report: JobReport }>) {
  return (
    <div className="space-y-4">
      <section className="rounded-2xl border border-(--line) bg-white/60 p-5">
        <h3 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          The read
        </h3>
        <p className="mt-2 text-sm leading-6 text-(--ink)">{report.fit_summary}</p>
      </section>

      <section className="rounded-2xl border border-(--line) bg-white/60 p-5">
        <h3 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          Resume tips
        </h3>
        {report.tips.length > 0 ? (
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
            {report.tips.map((tip) => (
              <li key={tip}>{tip}</li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-sm text-(--muted)">No tips in this report.</p>
        )}
      </section>
    </div>
  );
}

export function ReportTabs({ report }: Readonly<{ report: JobReport }>) {
  const [active, setActive] = useState<TabId>("gaps");

  return (
    <section>
      <div
        role="tablist"
        aria-label="Report sections"
        className="flex flex-wrap gap-2 border-b border-(--line) pb-2"
      >
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            id={`tab-${tab.id}`}
            aria-selected={active === tab.id}
            aria-controls={`panel-${tab.id}`}
            onClick={() => setActive(tab.id)}
            className={`rounded-full px-3 py-1 text-xs font-medium ${
              active === tab.id
                ? "bg-(--ink) text-(--paper)"
                : "bg-(--pill) text-(--ink)"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div
        role="tabpanel"
        id={`panel-${active}`}
        aria-labelledby={`tab-${active}`}
        className="mt-4"
      >
        <h2 className="sr-only">
          {TABS.find((tab) => tab.id === active)?.label}
        </h2>
        {active === "gaps" ? <Gaps report={report} /> : null}
        {active === "plan" ? <Plan report={report} /> : null}
        {active === "certs" ? <Certs report={report} /> : null}
        {active === "tips" ? <Tips report={report} /> : null}
      </div>
    </section>
  );
}
