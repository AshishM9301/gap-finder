import type { Metadata } from "next";
import Link from "next/link";

import { StatusPanel } from "@/components/status-panel";

export const metadata: Metadata = {
  title: "Status — gap-finder",
  description: "Whether every service in the local stack is up.",
};

export default function StatusPage() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-12">
      <header className="space-y-3">
        <p className="text-xs font-medium uppercase tracking-[0.25em] text-(--muted)">
          diagnostic
        </p>
        <h1 className="text-3xl font-semibold tracking-tight text-(--ink)">Status</h1>
        <p className="max-w-xl text-sm leading-6 text-(--muted)">
          The state of every service in this local stack. No session is needed and nothing about
          any session is shown.
        </p>
      </header>

      <StatusPanel />

      <footer className="border-t border-(--line) pt-6 text-sm">
        <Link className="underline decoration-(--line) underline-offset-4 hover:text-(--ink)" href="/">
          Back to gap-finder
        </Link>
      </footer>
    </main>
  );
}
