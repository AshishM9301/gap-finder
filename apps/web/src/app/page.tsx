import { ApiStatus } from "@/components/api-status";

const docsUrl = `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/docs`;

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col gap-12 px-6 py-16">
      <header className="space-y-4">
        <p className="text-xs font-medium uppercase tracking-[0.25em] text-(--muted)">
          local · private
        </p>
        <h1 className="text-4xl font-semibold tracking-tight text-(--ink)">gap-finder</h1>
        <p className="max-w-xl text-base leading-7 text-(--muted)">
          Upload a resume and a job description. Get the gaps, the courses that close them, and a
          score you can argue with. Nothing is kept.
        </p>
      </header>

      <ApiStatus />

      <footer className="mt-auto flex flex-wrap items-center justify-between gap-4 border-t border-(--line) pt-6 text-sm text-(--muted)">
        <span>App shell — upload and report arrive next.</span>
        <a
          className="underline decoration-(--line) underline-offset-4 hover:text-(--ink)"
          href={docsUrl}
          target="_blank"
          rel="noreferrer"
        >
          API docs
        </a>
      </footer>
    </main>
  );
}
