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
});
