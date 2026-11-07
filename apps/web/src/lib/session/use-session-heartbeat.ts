"use client";

import { useEffect, useRef } from "react";

import { heartbeatSession } from "@/lib/api/client";
import { createHeartbeatScheduler, type HeartbeatScheduler } from "./heartbeat";

const ACTIVITY_EVENTS = ["pointerdown", "keydown", "scroll", "touchstart"] as const;

/**
 * Sends `POST /api/v1/session/heartbeat` only when there is a reason to:
 * user activity, or the keep-alive view (the analysis/report step) while visible.
 */
export function useSessionHeartbeat({ keepAlive = false }: { keepAlive?: boolean } = {}): void {
  const schedulerRef = useRef<HeartbeatScheduler | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }

    const scheduler = createHeartbeatScheduler({
      send: () => heartbeatSession(),
      isActive: () => document.visibilityState === "visible",
    });
    schedulerRef.current = scheduler;

    const onActivity = () => scheduler.activity();
    for (const event of ACTIVITY_EVENTS) {
      window.addEventListener(event, onActivity, { passive: true });
    }

    return () => {
      for (const event of ACTIVITY_EVENTS) {
        window.removeEventListener(event, onActivity);
      }
      scheduler.dispose();
      schedulerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const scheduler = schedulerRef.current;
    if (!scheduler) {
      return;
    }
    if (keepAlive) {
      scheduler.startKeepAlive();
    } else {
      scheduler.stopKeepAlive();
    }
  }, [keepAlive]);
}
