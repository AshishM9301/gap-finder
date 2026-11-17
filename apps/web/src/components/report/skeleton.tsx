/**
 * The report's frame, before the report (T-049).
 *
 * The shape of what is coming is on screen from the first percent: the score header's frame and
 * the four section names — **the same names the real tabs carry** (`report-tabs.tsx`). The loader
 * and the report share one container in the page, so nothing jumps when the report arrives.
 *
 * Decorative only (`aria-hidden`): the live state is in the progress card's text. The placeholders
 * breathe with `motion-safe:`, so a reader who asked for less motion gets a still frame.
 */

/** Must match `TABS` in `report-tabs.tsx` — the structure test compares the two. */
const SECTIONS = ["Gaps", "Learning plan", "Certifications", "Resume tips & Fit"] as const;

const BLOCK = "rounded bg-(--pill) motion-safe:animate-pulse";

export function ReportSkeleton() {
  return (
    <div aria-hidden className="space-y-6">
      <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div className="space-y-3">
            <div className={`h-3 w-24 ${BLOCK}`} />
            <div className={`h-10 w-32 ${BLOCK}`} />
            <div className={`h-4 w-20 ${BLOCK}`} />
          </div>
          <div className="grid grid-cols-3 gap-2">
            {[0, 1, 2].map((index) => (
              <div key={index} className={`h-16 w-24 rounded-xl ${BLOCK}`} />
            ))}
          </div>
        </div>
        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          {[0, 1, 2, 3].map((index) => (
            <div key={index} className={`h-14 rounded-xl ${BLOCK}`} />
          ))}
        </div>
      </section>

      <section>
        <div className="flex flex-wrap gap-2 border-b border-(--line) pb-2">
          {SECTIONS.map((label) => (
            <span
              key={label}
              className="rounded-full bg-(--pill) px-3 py-1 text-xs font-medium text-(--muted)"
            >
              {label}
            </span>
          ))}
        </div>
        <p className="mt-4 text-sm text-(--muted)">
          These sections fill in when the report is ready.
        </p>
      </section>
    </div>
  );
}
