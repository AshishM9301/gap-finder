import type { JobReport } from "@/lib/api/client";
import { coverageNotes, type CoverageLine } from "@/lib/report/coverage";

function Note({ note }: Readonly<{ note: CoverageLine }>) {
  return (
    <li className="rounded-xl border border-(--line) px-4 py-3">
      <p className="text-(--ink)">{note.line}</p>
      <p className="mt-2 flex flex-wrap gap-2 text-xs text-(--muted)">
        {note.items.map((item) => (
          <span key={item} className="rounded-full bg-(--pill) px-2 py-1">
            {item}
          </span>
        ))}
      </p>
    </li>
  );
}

/**
 * "Outside our catalogue" (T-048). It is about **our** 350-skill limit, not the person: a skill the
 * catalogue cannot name is never a gap and never an "extra", and a claim the chain could not
 * evidence is not silently dropped — it is said here, once, quietly.
 */
export function CoverageNote({ report }: Readonly<{ report: JobReport }>) {
  const notes = coverageNotes(report);
  const lines = [notes.resume, notes.job, notes.resumeExclusions, notes.jobExclusions].filter(
    (note): note is CoverageLine => note !== null,
  );

  if (lines.length === 0) {
    return null;
  }

  return (
    <section
      aria-label="What is outside our catalogue"
      className="rounded-2xl border border-(--line) bg-white/60 p-6"
    >
      <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
        What we could not place
      </h2>
      <ul className="mt-3 space-y-2 text-sm">
        {lines.map((note) => (
          <Note key={note.line} note={note} />
        ))}
      </ul>
    </section>
  );
}
