import type { JobReport } from "@/lib/api/client";
import { coverageNotes, type CoverageLine, type UnreadNote, unreadNotes } from "@/lib/report/coverage";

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
      {/* T-073 R1: the chain's own reason per claim — never a blanket "we could not support". */}
      {note.reasons?.length ? (
        <ul className="mt-2 space-y-1 text-xs text-(--muted)">
          {note.reasons.map((reason) => (
            <li key={reason} className="italic">
              {reason}
            </li>
          ))}
        </ul>
      ) : null}
    </li>
  );
}

/**
 * "What we did not read" (T-072). A cut by the span budget is **not** an unsupported claim and not
 * a catalogue miss: it is a limitation of the analysis, stated once, in the chain's own words, in
 * the same quiet voice as the rest of this area. `aria-live="polite"` announces it without alarm.
 */
function Unread({ note }: Readonly<{ note: UnreadNote }>) {
  return (
    <section
      aria-label="What was not read"
      className="rounded-2xl border border-(--line) bg-white/60 p-6"
    >
      <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
        What we did not read
      </h2>
      <p aria-live="polite" className="mt-3 text-sm text-(--ink)">
        {note.line}
      </p>
    </section>
  );
}

/**
 * "Outside our catalogue" (T-048). It is about **our** 350-skill limit, not the person: a skill the
 * catalogue cannot name is never a gap and never an "extra", and a claim the chain could not
 * evidence is not silently dropped — it is said here, once, quietly. A claim the **document
 * refuted** gets its own line and the chain's reason (T-073 R1): it is not one we could not support.
 */
export function CoverageNote({ report }: Readonly<{ report: JobReport }>) {
  const notes = coverageNotes(report);
  const lines = [
    notes.resumeDenials,
    notes.jobDenials,
    notes.resumeExclusions,
    notes.jobExclusions,
    notes.resume,
    notes.job,
  ].filter((note): note is CoverageLine => note !== null);
  const unread = unreadNotes(report);

  if (lines.length === 0 && unread.length === 0) {
    return null;
  }

  return (
    <>
      {unread.map((note) => (
        <Unread key={note.line} note={note} />
      ))}
      {lines.length > 0 ? (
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
      ) : null}
    </>
  );
}
