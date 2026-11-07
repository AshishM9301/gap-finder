import assert from "node:assert/strict";
import test from "node:test";

import { HEARTBEAT_INTERVAL_MS, createHeartbeatScheduler } from "./heartbeat.ts";

interface FakeJob {
  at: number;
  callback: () => void;
}

function fakeTimers() {
  let time = 0;
  let nextId = 1;
  const jobs = new Map<number, FakeJob>();

  return {
    now: () => time,
    setTimeout: (callback: () => void, ms: number) => {
      const id = nextId;
      nextId += 1;
      jobs.set(id, { at: time + ms, callback });
      return id as unknown as ReturnType<typeof setTimeout>;
    },
    clearTimeout: (handle: ReturnType<typeof setTimeout>) => {
      jobs.delete(handle as unknown as number);
    },
    advance(ms: number) {
      const target = time + ms;
      for (;;) {
        let dueId: number | null = null;
        let dueAt = Number.POSITIVE_INFINITY;
        for (const [id, job] of jobs) {
          if (job.at <= target && job.at < dueAt) {
            dueId = id;
            dueAt = job.at;
          }
        }
        if (dueId === null) {
          break;
        }
        const job = jobs.get(dueId);
        jobs.delete(dueId);
        time = dueAt;
        job?.callback();
      }
      time = target;
    },
    pending: () => jobs.size,
  };
}

test("many events in a row produce one heartbeat per interval", () => {
  const timers = fakeTimers();
  let sends = 0;
  const scheduler = createHeartbeatScheduler({
    send: () => {
      sends += 1;
    },
    timers,
  });

  scheduler.activity();
  assert.equal(sends, 1);

  timers.advance(1000);
  scheduler.activity();
  timers.advance(1000);
  scheduler.activity();
  timers.advance(60_000);
  scheduler.activity();

  // Still inside the 3-minute window: exactly one request, one trailing timer.
  assert.equal(sends, 1);
  assert.equal(timers.pending(), 1);

  timers.advance(HEARTBEAT_INTERVAL_MS);
  assert.equal(sends, 2);

  // No further activity: the tab goes quiet.
  timers.advance(10 * HEARTBEAT_INTERVAL_MS);
  assert.equal(sends, 2);
  assert.equal(timers.pending(), 0);
});

test("an idle tab sends nothing", () => {
  const timers = fakeTimers();
  let sends = 0;
  createHeartbeatScheduler({
    send: () => {
      sends += 1;
    },
    timers,
  });

  timers.advance(10 * HEARTBEAT_INTERVAL_MS);

  assert.equal(sends, 0);
  assert.equal(timers.pending(), 0);
});

test("activity right before the window opens still produces a send", () => {
  const timers = fakeTimers();
  let sends = 0;
  const scheduler = createHeartbeatScheduler({
    send: () => {
      sends += 1;
    },
    timers,
  });

  scheduler.activity();
  timers.advance(HEARTBEAT_INTERVAL_MS - 1000);
  scheduler.activity();
  assert.equal(sends, 1);

  timers.advance(1000);
  assert.equal(sends, 2);
});

test("the keep-alive view sends every interval even without input", () => {
  const timers = fakeTimers();
  let sends = 0;
  const scheduler = createHeartbeatScheduler({
    send: () => {
      sends += 1;
    },
    timers,
  });

  scheduler.startKeepAlive();
  timers.advance(HEARTBEAT_INTERVAL_MS);
  assert.equal(sends, 1);

  timers.advance(HEARTBEAT_INTERVAL_MS);
  assert.equal(sends, 2);

  scheduler.stopKeepAlive();
  timers.advance(5 * HEARTBEAT_INTERVAL_MS);
  assert.equal(sends, 2);
});

test("a hidden tab does not heartbeat even on the keep-alive view", () => {
  const timers = fakeTimers();
  let sends = 0;
  let visible = false;
  const scheduler = createHeartbeatScheduler({
    send: () => {
      sends += 1;
    },
    timers,
    isActive: () => visible,
  });

  scheduler.startKeepAlive();
  timers.advance(3 * HEARTBEAT_INTERVAL_MS);
  assert.equal(sends, 0);

  visible = true;
  timers.advance(HEARTBEAT_INTERVAL_MS);
  assert.equal(sends, 1);
});

test("dispose clears every pending timer", () => {
  const timers = fakeTimers();
  let sends = 0;
  const scheduler = createHeartbeatScheduler({
    send: () => {
      sends += 1;
    },
    timers,
  });

  scheduler.startKeepAlive();
  scheduler.dispose();
  timers.advance(5 * HEARTBEAT_INTERVAL_MS);

  assert.equal(sends, 0);
  assert.equal(timers.pending(), 0);
});
