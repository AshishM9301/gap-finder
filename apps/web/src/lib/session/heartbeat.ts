/**
 * Activity-driven heartbeat scheduler (AD-014).
 *
 * Rules:
 *  - Activity is the only trigger outside the analysis/report view.
 *  - At most one send per `intervalMs` (3 minutes).
 *  - While activity continues, at least one send per interval (a trailing timer).
 *  - No activity and no keep-alive => no timers, no requests. An idle tab goes quiet.
 *  - Keep-alive (analysis/report view) sends every interval while the tab is active.
 *
 * The timers are injectable so the rules are unit-tested without waiting.
 */

export const HEARTBEAT_INTERVAL_MS = 3 * 60 * 1000;

export interface HeartbeatTimers {
  now(): number;
  setTimeout(callback: () => void, ms: number): ReturnType<typeof setTimeout>;
  clearTimeout(handle: ReturnType<typeof setTimeout>): void;
}

export interface HeartbeatSchedulerOptions {
  send: () => void | Promise<unknown>;
  intervalMs?: number;
  timers?: HeartbeatTimers;
  /** Keep-alive ticks only send while this is true (the hook uses page visibility). */
  isActive?: () => boolean;
}

export interface HeartbeatScheduler {
  /** Record one user interaction. */
  activity(): void;
  startKeepAlive(): void;
  stopKeepAlive(): void;
  dispose(): void;
}

const defaultTimers: HeartbeatTimers = {
  now: () => Date.now(),
  setTimeout: (callback, ms) => setTimeout(callback, ms),
  clearTimeout: (handle) => clearTimeout(handle),
};

export function createHeartbeatScheduler(
  options: HeartbeatSchedulerOptions,
): HeartbeatScheduler {
  const interval = options.intervalMs ?? HEARTBEAT_INTERVAL_MS;
  const timers = options.timers ?? defaultTimers;
  const isActive = options.isActive ?? (() => true);

  let lastSentAt: number | null = null;
  let pendingActivity = false;
  let trailing: ReturnType<typeof setTimeout> | null = null;
  let keepAlive: ReturnType<typeof setTimeout> | null = null;

  function fire(): void {
    lastSentAt = timers.now();
    pendingActivity = false;
    try {
      void Promise.resolve(options.send()).catch(() => {
        // A failed heartbeat must never break the UI or log user content.
      });
    } catch {
      // Same: swallow.
    }
  }

  function scheduleTrailing(): void {
    if (trailing !== null || lastSentAt === null) {
      return;
    }
    const delay = Math.max(0, lastSentAt + interval - timers.now());
    trailing = timers.setTimeout(() => {
      trailing = null;
      if (pendingActivity) {
        fire();
      }
    }, delay);
  }

  return {
    activity(): void {
      const now = timers.now();
      if (lastSentAt === null || now - lastSentAt >= interval) {
        if (trailing !== null) {
          timers.clearTimeout(trailing);
          trailing = null;
        }
        fire();
        return;
      }
      // Inside the throttle window: remember the activity and make sure the window's
      // last moment produces a send, so continuous activity is not starved.
      pendingActivity = true;
      scheduleTrailing();
    },

    startKeepAlive(): void {
      if (keepAlive !== null) {
        return;
      }
      const tick = () => {
        if (isActive()) {
          fire();
        }
        keepAlive = timers.setTimeout(tick, interval);
      };
      keepAlive = timers.setTimeout(tick, interval);
    },

    stopKeepAlive(): void {
      if (keepAlive !== null) {
        timers.clearTimeout(keepAlive);
        keepAlive = null;
      }
    },

    dispose(): void {
      if (trailing !== null) {
        timers.clearTimeout(trailing);
        trailing = null;
      }
      if (keepAlive !== null) {
        timers.clearTimeout(keepAlive);
        keepAlive = null;
      }
      pendingActivity = false;
    },
  };
}
