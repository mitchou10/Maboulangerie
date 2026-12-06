import { afterEach, describe, expect, it, vi } from "vitest";

import { type QueueState, fetchQueues, hasNoWorker, isBusy, mapQueue } from "./useQueues";

const raw = {
  service_id: "s1",
  service_name: "OCR",
  pending: 3,
  running: 1,
  oldest_pending_age_seconds: 42.5,
  workers: 2,
  concurrency: 4,
  stalled: false,
  stalled_running: 0,
};

const state = (overrides: Partial<QueueState> = {}): QueueState => ({ ...mapQueue(raw), ...overrides });

describe("useQueues", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("maps the line of a service", () => {
    expect(mapQueue(raw)).toEqual({
      serviceId: "s1",
      serviceName: "OCR",
      pending: 3,
      running: 1,
      oldestPendingAgeSeconds: 42.5,
      workers: 2,
      concurrency: 4,
      stalled: false,
      stalledRunning: 0,
    });
    expect(mapQueue({ ...raw, oldest_pending_age_seconds: null }).oldestPendingAgeSeconds).toBeNull();
  });

  it("asks for every queue, or for one service", async () => {
    const fetchMock = vi.fn().mockImplementation(async () => new Response(JSON.stringify([raw]), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);

    expect(await fetchQueues()).toHaveLength(1);
    await fetchQueues("s 1");

    expect(String(fetchMock.mock.calls[0][0])).toMatch(/\/api\/queues$/);
    expect(String(fetchMock.mock.calls[1][0])).toContain("/api/queues?service_id=s%201");
  });

  it("knows when tasks wait with nobody to take them", () => {
    expect(hasNoWorker(state({ pending: 2, workers: 0 }))).toBe(true);
    expect(hasNoWorker(state({ pending: 0, workers: 0 }))).toBe(false);
    expect(hasNoWorker(state({ pending: 2, workers: 1 }))).toBe(false);
  });

  it("knows when a line still moves or is stuck", () => {
    expect(isBusy(state({ pending: 0, running: 0 }))).toBe(false);
    expect(isBusy(state({ pending: 1, running: 0 }))).toBe(true);
    expect(isBusy(state({ pending: 0, running: 1 }))).toBe(true);
    expect(isBusy(state({ pending: 0, running: 0, stalled: true }))).toBe(true);
  });
});
