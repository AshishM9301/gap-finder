import Link from "next/link";

import { ReportPage } from "@/components/report/report-page";

export default async function AnalysisPage({
  params,
}: Readonly<{ params: Promise<{ jobId: string }> }>) {
  const { jobId } = await params;

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-12">
      <header className="space-y-2">
        <p className="text-xs font-medium uppercase tracking-[0.25em] text-(--muted)">
          <Link
            className="underline decoration-(--line) underline-offset-4 hover:text-(--ink)"
            href="/"
          >
            Back to the analyses
          </Link>
        </p>
        <h1 className="text-3xl font-semibold tracking-tight text-(--ink)">Your report</h1>
      </header>

      <ReportPage jobId={jobId} />
    </main>
  );
}
