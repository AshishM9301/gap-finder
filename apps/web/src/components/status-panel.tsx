"use client";

import { useEffect, useState } from "react";

import { getStatus } from "@/lib/api/client";
import { loadStatus, type ServiceState, type StatusView } from "@/lib/status";

const ROWS: { key: keyof Pick<StatusView, "api" | "db" | "redis" | "ai">; label: string }[] = [
  { key: "api", label: "API" },
  { key: "db", label: "Database" },
  { key: "redis", label: "Redis" },
  { key: "ai", label: "AI service" },
];

function tone(state: ServiceState): string {
  if (state === "ok") {
    return "bg-(--pill) text-(--ok)";
  }
  if (state === "down") {
    return "bg-(--pill) text-(--bad)";
  }
  return "bg-(--pill) text-(--muted)";
}

export function StatusPanel() {
  const [status, setStatus] = useState<StatusView | null>(null);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    let active = true;
    // Kick off after mount; the setState lands in a microtask, not inside the effect body.
    void loadStatus(() => getStatus()).then((next) => {
      if (active) {
        setStatus(next);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  async function refresh() {
    setChecking(true);
    const next = await loadStatus(() => getStatus());
    setStatus(next);
    setChecking(false);
  }

  return (
    <section className="rounded-2xl border border-(--line) bg-white/60 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-sm font-semibold uppercase tracking-[0.15em] text-(--muted)">
          Services
        </h2>
        <button
          type="button"
          onClick={() => void refresh()}
          disabled={checking}
          className="rounded-full border border-(--line) px-4 py-2 text-sm font-medium disabled:opacity-50"
        >
          {checking ? "Checking…" : "Refresh"}
        </button>
      </div>

      {status === null ? (
        <p className="mt-4 text-sm text-(--muted)">Checking…</p>
      ) : (
        <>
          <ul className="mt-4 divide-y divide-(--line)">
            {ROWS.map(({ key, label }) => (
              <li key={key} className="flex items-center justify-between gap-4 py-3">
                <span className="text-sm">{label}</span>
                <span
                  className={`rounded-full px-3 py-1 text-xs font-medium uppercase tracking-[0.1em] ${tone(
                    status[key],
                  )}`}
                >
                  {status[key]}
                </span>
              </li>
            ))}
          </ul>

          {status.reachable ? (
            <p className="mt-4 text-xs text-(--muted)">
              Checked at {status.checkedAt ? new Date(status.checkedAt).toLocaleTimeString() : "—"}.
            </p>
          ) : (
            <p className="mt-4 text-sm text-(--bad)">
              The dashboard cannot reach the API service. The other states are unknown until it
              answers.
            </p>
          )}
        </>
      )}
    </section>
  );
}
