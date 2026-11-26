import type { JobReport } from "@/lib/api/client";
import { coverageNotes } from "@/lib/report/coverage";
import {
  bandLabel,
  confidenceState,
  factorRows,
  judgementView,
  reportCounts,
  scoreLabel,
} from "@/lib/report/view";

function Count({ label, value }: Readonly<{ label: string; value: number }>) {
  return (
    <div className="rounded-xl bg-(--pill) px-4 py-3 text-center">
      <dt className="text-[0.7rem] font-medium uppercase tracking-[0.15em] text-(--muted)">
        {label}
      </dt>
      <dd className="text-2xl font-semibold text-(--ink)">{value}</dd>
    </div>
  );
}

export function ScoreHeader({ report }: Readonly<{ report: JobReport }>) {
  const counts = reportCounts(report);
  const confidence = confidenceState(report);
  const mentioned = judgementView(report).mentionedCount;

  return (
    <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <p className="text-xs font-medium uppercase tracking-[0.2em] text-(--muted)">
            Match score
          </p>
          <p className="mt-1 flex items-baseline gap-1">
            <span className="text-5xl font-semibold tracking-tight text-(--ink)">
              {scoreLabel(report)}
            </span>
            <span className="text-sm text-(--muted)">/ 100</span>
          </p>
          <p className="mt-2 text-sm font-medium text-(--ink)">{bandLabel(report.band)}</p>
          {/* T-048: the score is computed over what the catalogue could resolve — say so. */}
          <p className="mt-1 text-xs text-(--muted)">{coverageNotes(report).denominator}</p>
          {/* T-073: "matched" is not "proven". The count is stated with the score it qualifies. */}
          {mentioned > 0 ? (
            <p className="mt-1 text-xs text-(--muted)">
              {mentioned} {mentioned === 1 ? "matched skill was" : "matched skills were"} only
              mentioned in your document — not shown to be used.
            </p>
          ) : null}
        </div>

        <dl className="grid grid-cols-3 gap-2">
          <Count label="Matched" value={counts.matched} />
          <Count label="Gaps" value={counts.missing} />
          <Count label="Extra" value={counts.excess} />
        </dl>
      </div>

      {confidence.visible ? (
        <div
          role="status"
          className="mt-4 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900"
        >
          <p className="font-medium">Low confidence</p>
          <p className="mt-1">
            The self-check did not pass: {confidence.checks.join(", ")}. The numbers are still the
            computed ones — treat the report with care.
          </p>
        </div>
      ) : null}

      <ul className="mt-6 grid gap-3 text-sm sm:grid-cols-2">
        {factorRows(report.factors, report.seniority_note).map((row) => (
          <li key={row.label} className="rounded-xl border border-(--line) px-4 py-3">
            <div className="flex items-baseline justify-between gap-3">
              <span className="font-medium text-(--ink)">{row.label}</span>
              <span className="font-mono text-(--ink)">{row.value}</span>
            </div>
            <p className="mt-1 text-xs text-(--muted)">{row.detail}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
