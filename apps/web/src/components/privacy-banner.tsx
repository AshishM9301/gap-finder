export function PrivacyBanner() {
  return (
    <div role="note" className="border-b border-(--line) bg-(--pill) px-4 py-3 text-sm text-(--ink)">
      <p className="mx-auto flex max-w-3xl items-start gap-3">
        <span
          aria-hidden
          className="mt-1.5 inline-block size-2 shrink-0 rounded-full bg-(--ok)"
        />
        <span>
          <strong className="font-semibold">Nothing is stored.</strong> Closing this tab permanently
          deletes your file and results.
        </span>
      </p>
    </div>
  );
}
