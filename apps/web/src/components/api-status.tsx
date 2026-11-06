"use client";

import { useQuery } from "@tanstack/react-query";

import { ApiError, health } from "@/lib/api/client";

function Pill({ label, value, ok }: Readonly<{ label: string; value: string; ok: boolean }>) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full bg-(--pill) px-3 py-1 text-xs font-medium ${
        ok ? "text-(--ok)" : "text-(--bad)"
      }`}
    >
      <span
        aria-hidden
        className={`size-1.5 rounded-full ${ok ? "bg-(--ok)" : "bg-(--bad)"}`}
      />
      <span className="uppercase tracking-[0.1em]">{label}</span>
      <span className="text-(--ink)">{value}</span>
    </span>
  );
}

export function ApiStatus() {
  const { data, error, isPending } = useQuery({
    queryKey: ["health"],
    queryFn: () => health(),
    refetchInterval: 15_000,
  });

  const failure =
    error instanceof ApiError
      ? `${error.code}: ${error.message}`
      : error
        ? "API unreachable."
        : null;

  return (
    <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          API status
        </h2>
        <span className="text-xs text-(--muted)">GET /api/v1/health</span>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        {isPending ? <span className="text-sm text-(--muted)">Checking…</span> : null}

        {data ? (
          <>
            <Pill label="api" value={data.status} ok={data.status === "ok"} />
            <Pill label="db" value={data.db} ok={data.db === "ok"} />
            <Pill label="redis" value={data.redis} ok={data.redis === "ok"} />
          </>
        ) : null}

        {failure ? <Pill label="api" value={failure} ok={false} /> : null}
      </div>
    </section>
  );
}
