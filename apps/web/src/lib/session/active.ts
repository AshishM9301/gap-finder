/**
 * Does this tab have a session yet?
 *
 * The API creates a session only when a file is uploaded, and every session-scoped route answers
 * 404 without one — so the analyses list must not ask before that point (a first load must be
 * silent). The flag lives in `sessionStorage`: it is per tab, survives a reload, and a new tab
 * starts clean, which matches "nothing outlives the tab".
 */

const KEY = "gapfinder.session-active";
const EVENT = "gapfinder:session-active";

function store(): Storage | null {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}

export function hasActiveSession(): boolean {
  return store()?.getItem(KEY) === "1";
}

export function markSessionActive(): void {
  const storage = store();
  if (!storage) {
    return;
  }
  storage.setItem(KEY, "1");
  window.dispatchEvent(new Event(EVENT));
}

export function clearSessionActive(): void {
  const storage = store();
  if (!storage) {
    return;
  }
  storage.removeItem(KEY);
  window.dispatchEvent(new Event(EVENT));
}

export function onSessionActiveChange(listener: () => void): () => void {
  if (typeof window === "undefined") {
    return () => undefined;
  }
  window.addEventListener(EVENT, listener);
  return () => window.removeEventListener(EVENT, listener);
}
