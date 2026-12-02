import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchTaskStats, formatDuration } from "./useTaskStats";

const raw = {
  days: 7,
  total: 4,
  by_status: { pending: 1, running: 1, succeeded: 1, failed: 1 },
  success_rate: 0.5,
  average_duration_seconds: 2.5,
  p95_duration_seconds: 4,
  timeline: [{ day: "2026-12-04", total: 4, succeeded: 1, failed: 1 }],
  services: [
    {
      service_id: "s1",
      service_name: "OCR",
      total: 4,
      succeeded: 1,
      running: 1,
      failed: 1,
      average_duration_seconds: 2.5,
      p95_duration_seconds: 4,
    },
  ],
  tasks: [
    {
      service_id: "s1",
      service_name: "OCR",
      task_name: "ocr",
      total: 4,
      succeeded: 1,
      failed: 1,
      in_progress: 2,
      error_rate: 0.5,
      average_duration_seconds: 2.5,
      p95_duration_seconds: 4,
      max_duration_seconds: 5,
      last_used_at: "2026-12-04T10:00:00Z",
    },
  ],
  recent_failures: [
    {
      id: "t1",
      service_id: "s1",
      service_name: "OCR",
      task_name: "ocr",
      status: "failed",
      progress: 30,
      progress_message: null,
      error: "boom",
      created_at: "2026-12-04T10:00:00Z",
      started_at: null,
      finished_at: "2026-12-04T10:00:03Z",
    },
  ],
};

describe("fetchTaskStats", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("asks for the period and the scope, and maps every figure", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(raw), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);

    const stats = await fetchTaskStats(30, "all");

    expect(String(fetchMock.mock.calls[0][0])).toContain("/api/tasks/stats?days=30&scope=all");
    expect(stats.byStatus).toEqual({ pending: 1, running: 1, succeeded: 1, failed: 1 });
    expect(stats.successRate).toBe(0.5);
    expect(stats.p95DurationSeconds).toBe(4);
    expect(stats.services[0]).toMatchObject({ serviceName: "OCR", succeeded: 1, p95DurationSeconds: 4 });
    expect(stats.tasks[0]).toEqual({
      serviceId: "s1",
      serviceName: "OCR",
      taskName: "ocr",
      total: 4,
      succeeded: 1,
      failed: 1,
      inProgress: 2,
      errorRate: 0.5,
      averageDurationSeconds: 2.5,
      p95DurationSeconds: 4,
      maxDurationSeconds: 5,
      lastUsedAt: "2026-12-04T10:00:00Z",
    });
    expect(stats.recentFailures[0]).toMatchObject({ id: "t1", error: "boom", taskName: "ocr" });
  });
});

describe("formatDuration", () => {
  it("writes a duration the way it is read", () => {
    expect(formatDuration(null)).toBe("—");
    expect(formatDuration(0.85)).toBe("850 ms");
    expect(formatDuration(4.25)).toBe("4,3 s");
    expect(formatDuration(185)).toBe("3 min 05 s");
  });
});
