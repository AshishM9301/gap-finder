import type { Metadata } from "next";

import { OpsPage } from "@/components/ops/ops-page";

// A local operator tool: not linked from the public pages, and not for a crawler.
export const metadata: Metadata = {
  title: "gap-finder · ops",
  robots: { index: false, follow: false },
};

export default function OpsRoute() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-8 px-6 py-12">
      <header className="space-y-2">
        <p className="text-xs font-medium uppercase tracking-[0.25em] text-(--muted)">
          Local · operator
        </p>
        <h1 className="text-3xl font-semibold tracking-tight text-(--ink)">Operations</h1>
      </header>

      <OpsPage />
    </main>
  );
}
