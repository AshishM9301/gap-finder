"use client";

import { useMutation } from "@tanstack/react-query";
import { useRef, useState } from "react";

import { ApiError, endSession } from "@/lib/api/client";
import { clearSessionActive } from "@/lib/session/active";

export function EndSession({ onEnded }: Readonly<{ onEnded: () => void }>) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => endSession(),
    onSuccess: () => {
      clearSessionActive();
      dialogRef.current?.close();
      onEnded();
    },
    onError: (cause) => {
      setError(
        cause instanceof ApiError ? cause.message : "Could not end the session. Please try again.",
      );
    },
  });

  function open() {
    setError(null);
    dialogRef.current?.showModal();
  }

  return (
    <>
      <button
        type="button"
        onClick={open}
        className="rounded-full border border-(--line) px-4 py-2 text-sm font-medium text-(--ink) hover:border-(--ink)"
      >
        End session
      </button>

      <dialog
        ref={dialogRef}
        aria-labelledby="end-session-title"
        className="m-auto w-[min(92vw,32rem)] rounded-2xl border border-(--line) bg-(--paper) p-6 text-(--ink) backdrop:bg-black/40"
      >
        <h2 id="end-session-title" className="text-lg font-semibold">
          End this session?
        </h2>
        <p className="mt-2 text-sm text-(--muted)">
          This deletes your uploaded files, the job description and any results — permanently.
          Nothing can be recovered.
        </p>

        <div className="mt-5 rounded-xl border border-(--line) p-4">
          <button
            type="button"
            disabled
            className="rounded-full bg-(--pill) px-4 py-2 text-sm font-medium text-(--muted)"
          >
            Download report
          </button>
          <p className="mt-2 text-xs text-(--muted)">
            Available when an analysis report exists — that workflow arrives in a later release.
          </p>
        </div>

        {error ? (
          <p role="alert" className="mt-4 text-sm text-(--bad)">
            {error}
          </p>
        ) : null}

        <div className="mt-6 flex flex-wrap justify-end gap-3">
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            className="rounded-full border border-(--line) px-4 py-2 text-sm font-medium"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => mutation.mutate()}
            disabled={mutation.isPending}
            className="rounded-full bg-(--bad) px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
          >
            {mutation.isPending ? "Deleting…" : "Delete everything"}
          </button>
        </div>
      </dialog>
    </>
  );
}
