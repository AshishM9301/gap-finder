"use client";

export function Evidence({
  jd,
  doc,
}: Readonly<{ jd: string; doc: string | null }>) {
  return (
    <details className="mt-3 rounded-xl border border-(--line) bg-(--pill)/40 px-3 py-2 text-xs">
      <summary className="cursor-pointer font-medium text-(--ink)">Why?</summary>
      <dl className="mt-2 space-y-2">
        <div>
          <dt className="font-medium text-(--muted)">The job says</dt>
          <dd className="italic">&ldquo;{jd}&rdquo;</dd>
        </div>
        <div>
          <dt className="font-medium text-(--muted)">Your document says</dt>
          <dd className="italic">
            {doc ? <>&ldquo;{doc}&rdquo;</> : "Nothing — this is a gap."}
          </dd>
        </div>
      </dl>
    </details>
  );
}
