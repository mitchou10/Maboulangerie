import { afterEach, describe, expect, it, vi } from "vitest";

import { isActive, useTasks } from "./useTasks";

const rawTask = (overrides: Record<string, unknown> = {}) => ({
  id: "t1",
  service_id: "s1",
  service_name: "OCR",
  task_name: "ocr",
  status: "running",
  progress: 40,
  progress_message: "Page 1/3",
  error: null,
  created_at: "2026-12-04T10:00:00Z",
  started_at: "2026-12-04T10:00:01Z",
  finished_at: null,
  ...overrides,
});

function stubFetch(body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("useTasks", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("maps a page of tasks and asks the API for that page, filtered by state", async () => {
    const fetchMock = stubFetch({ items: [rawTask()], total: 25 });
    const { tasks, total, fetchTasks } = useTasks();

    await fetchTasks(2, "running");

    const url = String(fetchMock.mock.calls[0][0]);
    expect(url).toContain("/api/tasks?");
    expect(url).toContain("limit=12");
    expect(url).toContain("offset=24");
    expect(url).toContain("status=running");
    expect(total.value).toBe(25);
    expect(tasks.value[0]).toMatchObject({
      id: "t1",
      serviceName: "OCR",
      taskName: "ocr",
      status: "running",
      progress: 40,
      progressMessage: "Page 1/3",
      startedAt: "2026-12-04T10:00:01Z",
      finishedAt: null,
    });
  });

  it("does not filter when no state is chosen", async () => {
    const fetchMock = stubFetch({ items: [], total: 0 });

    await useTasks().fetchTasks(0, "");

    expect(String(fetchMock.mock.calls[0][0])).not.toContain("status=");
  });

  it("reads the data of a task and its logs", async () => {
    stubFetch({
      ...rawTask({ status: "succeeded" }),
      input: { s3_key: "a.pdf" },
      params: { threshold: 0.5 },
      output: { pages: [] },
    });
    const { fetchTask } = useTasks();

    const task = await fetchTask("t1");

    expect(task.input).toEqual({ s3_key: "a.pdf" });
    expect(task.params).toEqual({ threshold: 0.5 });
    expect(task.output).toEqual({ pages: [] });

    stubFetch({
      items: [{ id: 7, level: "warning", message: "blur", created_at: "2026-12-04T10:00:02Z" }],
      total: 1,
    });
    const logs = await useTasks().fetchTaskLogs("t1");
    expect(logs).toEqual({
      items: [{ id: 7, level: "warning", message: "blur", createdAt: "2026-12-04T10:00:02Z" }],
      total: 1,
    });
  });

  it("knows which tasks are still moving", () => {
    expect(isActive({ status: "pending" })).toBe(true);
    expect(isActive({ status: "running" })).toBe(true);
    expect(isActive({ status: "succeeded" })).toBe(false);
    expect(isActive({ status: "failed" })).toBe(false);
  });

  it("keeps null for a task that was not measured, and maps the measure of one that was", async () => {
    const { fetchTask, listTasks } = useTasks();

    stubFetch({ items: [rawTask()], total: 1 });
    expect((await listTasks()).items[0]).toMatchObject({
      energyKwh: null,
      emissionsKg: null,
      emissionsEstimated: null,
      waitSeconds: null,
      runSeconds: null,
    });

    stubFetch({
      ...rawTask({ status: "succeeded", energy_kwh: 0.000002, emissions_kg: 1e-7, emissions_estimated: true }),
      input: null,
      params: null,
      output: null,
      worker_instance: "w-1",
      emissions: {
        energy_kwh: 0.000002,
        emissions_kg: 1e-7,
        cpu_energy_kwh: 0.0000015,
        ram_energy_kwh: 0.0000005,
        cpu_utilisation_percent: 91,
        ram_peak_bytes: 500000000,
        estimated: true,
        country_iso_code: "FRA",
      },
    });
    const detail = await fetchTask("t1");

    expect(detail).toMatchObject({ energyKwh: 0.000002, emissionsEstimated: true, workerInstance: "w-1" });
    expect(detail.emissions).toMatchObject({
      cpuEnergyKwh: 0.0000015,
      gpuEnergyKwh: null,
      durationSeconds: null,
      ramPeakBytes: 500000000,
      countryIsoCode: "FRA",
    });

    stubFetch({ ...rawTask(), input: null, params: null, output: null });
    expect((await fetchTask("t1")).emissions).toBeNull();
  });

  it("maps the wait and the run, and where a task that is not finished stands", async () => {
    const { fetchTask, listTasks } = useTasks();

    stubFetch({ items: [rawTask()], total: 1 });
    expect((await listTasks()).items[0]).toMatchObject({ waitSeconds: null, runSeconds: null });

    stubFetch({ items: [rawTask({ wait_seconds: 2.5, run_seconds: 7 })], total: 1 });
    expect((await listTasks()).items[0]).toMatchObject({ waitSeconds: 2.5, runSeconds: 7 });

    stubFetch({
      ...rawTask({ status: "pending" }),
      input: null,
      params: null,
      output: null,
      queue: {
        queue_position: 3,
        queue_length: 9,
        eta_low_seconds: 20,
        eta_high_seconds: 60,
        longer_than_usual: false,
      },
    });
    expect((await fetchTask("t1")).queue).toEqual({
      position: 3,
      length: 9,
      etaLowSeconds: 20,
      etaHighSeconds: 60,
      longerThanUsual: false,
    });

    stubFetch({ ...rawTask({ status: "succeeded" }), input: null, params: null, output: null });
    expect((await fetchTask("t1")).queue).toBeNull();
  });
});
