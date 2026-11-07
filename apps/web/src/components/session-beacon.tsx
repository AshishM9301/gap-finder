"use client";

import { useEffect } from "react";

import { SESSION_END_PATH } from "@/lib/api/client";

/**
 * `pagehide` is the reliable goodbye (it fires on tab close, navigation and bfcache).
 * `sendBeacon` can only POST and sends no body and no content type — exactly what
 * `POST /api/v1/session/end` expects. Without the cookie it is a no-op.
 */
export function SessionBeacon() {
  useEffect(() => {
    const onPageHide = () => {
      navigator.sendBeacon(SESSION_END_PATH);
    };

    window.addEventListener("pagehide", onPageHide);
    return () => window.removeEventListener("pagehide", onPageHide);
  }, []);

  return null;
}
