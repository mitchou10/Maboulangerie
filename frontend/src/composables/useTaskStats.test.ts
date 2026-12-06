import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchTaskStats, formatDuration, noEmissions } from "./useTaskStats";

const rawEmissions = {
  measured: 3,
  estimated: 2,
  energy_kwh: 0.0006,
  emissions_kg: 0.00003,
  cpu_energy_kwh: 0.0004,
  ram_energy_kwh: 0.0002,
  gpu_energy_kwh: 0,
  average_energy_kwh: 0.0002,
  average_emissions_kg: 0.00001,
  average_cpu_utilisation_percent: 80,
  p95_ram_peak_bytes: 1000,
  max_ram_peak_bytes: 2000,
};

const raw = {
  days: 7,
  total: 4,
  by_status: { pending: 1, running: 1, succeeded: 1, failed: 1 },
  success_rate: 0.5,
  average_duration_seconds: 2.5,
  p95_duration_seconds: 4,
  emissions: rawEmissions,
  timeline: [
    { day: "2026-12-04", total: 4, succeeded: 1, failed: 1, energy_kwh: 0.0006, emissions_kg: 0.00003 },
  ],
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
      emissions: rawEmissions,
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
      average_wait_seconds: 1.5,
      p95_wait_seconds: 3,
      max_wait_seconds: 4,
      last_used_at: "2026-12-04T10:00:00Z",
      emissions: rawEmissions,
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

const expectedEmissions = {
  measured: 3,
  estimated: 2,
  energyKwh: 0.0006,
  emissionsKg: 0.00003,
  cpuEnergyKwh: 0.0004,
  ramEnergyKwh: 0.0002,
  gpuEnergyKwh: 0,
  averageEnergyKwh: 0.0002,
  averageEmissionsKg: 0.00001,
  averageCpuUtilisationPercent: 80,
  p95RamPeakBytes: 1000,
  maxRamPeakBytes: 2000,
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
      averageWaitSeconds: 1.5,
      p95WaitSeconds: 3,
      maxWaitSeconds: 4,
      lastUsedAt: "2026-12-04T10:00:00Z",
      emissions: expectedEmissions,
    });
    expect(stats.recentFailures[0]).toMatchObject({ id: "t1", error: "boom", taskName: "ocr" });
  });

  it("maps the consumption of the period, of each service, task and day", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(raw), { status: 200 })));

    const stats = await fetchTaskStats(7, "mine");

    expect(stats.emissions).toEqual(expectedEmissions);
    expect(stats.services[0].emissions).toEqual(expectedEmissions);
    expect(stats.timeline[0]).toMatchObject({ day: "2026-12-04", energyKwh: 0.0006, emissionsKg: 0.00003 });
  });

  it("keeps null for a wait that does not exist yet (an older backend sends none)", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(raw), { status: 200 })));

    const stats = await fetchTaskStats(7, "mine");

    expect(stats.services[0]).toMatchObject({
      averageWaitSeconds: null,
      p95WaitSeconds: null,
      maxWaitSeconds: null,
    });
  });

  it("keeps null for what was not measured, and has no consumption when the backend sends none", async () => {
    const bare = { ...raw, emissions: undefined, services: [{ ...raw.services[0], emissions: undefined }] };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(bare), { status: 200 })));

    const stats = await fetchTaskStats(7, "mine");

    expect(stats.emissions).toEqual(noEmissions());
    expect(stats.services[0].emissions.averageEnergyKwh).toBeNull();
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
