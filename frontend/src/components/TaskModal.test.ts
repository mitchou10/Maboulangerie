import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Task, TaskDetail } from "@/composables/useTasks";

import TaskModal from "./TaskModal.vue";

const summary: Task = {
  id: "t1",
  serviceId: "s1",
  serviceName: "OCR",
  taskName: "ocr",
  status: "running",
  progress: 33,
  progressMessage: "Page 1/3",
  error: null,
  createdAt: "2026-12-04T10:00:00Z",
  startedAt: "2026-12-04T10:00:01Z",
  finishedAt: null,
  energyKwh: null,
  emissionsKg: null,
  emissionsEstimated: null,
  waitSeconds: null,
  runSeconds: null,
};

const detail = (overrides: Partial<TaskDetail> = {}): TaskDetail => ({
  ...summary,
  input: { s3_key: "a.pdf" },
  params: { threshold: 0.5 },
  output: null,
  emissions: null,
  workerInstance: null,
  queue: null,
  ...overrides,
});

const fetchTask = vi.fn();
const fetchTaskLogs = vi.fn();

vi.mock("@/composables/useTasks", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/composables/useTasks")>()),
  useTasks: () => ({ fetchTask, fetchTaskLogs }),
}));

const stubs = {
  DsfrModal: { props: ["opened", "title"], template: "<div class='modal'><slot /></div>" },
  TaskStatusBadge: { props: ["status"], template: "<span class='status'>{{ status }}</span>" },
  PaginationBar: true,
};

describe("TaskModal", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    fetchTask.mockReset().mockResolvedValue(detail());
    fetchTaskLogs.mockReset().mockResolvedValue({
      items: [
        { id: 1, level: "info", message: "Reading a.pdf", createdAt: "2026-12-04T10:00:01Z" },
        { id: 2, level: "error", message: "blurry page", createdAt: "2026-12-04T10:00:02Z" },
      ],
      total: 2,
    });
  });
  afterEach(() => vi.useRealTimers());

  it("shows the state, the data and the logs of the task", async () => {
    const wrapper = mount(TaskModal, { props: { task: summary }, global: { stubs } });
    await flushPromises();

    expect(wrapper.find(".status").text()).toBe("running");
    expect(wrapper.find("progress").attributes("value")).toBe("33");
    expect(wrapper.text()).toContain("Page 1/3");
    expect(wrapper.text()).toContain("Entrée");
    expect(wrapper.text()).toContain('"s3_key": "a.pdf"');
    expect(wrapper.text()).toContain("Sortie — aucune");
    expect(wrapper.findAll(".task-modal__logs li").map((li) => li.text())).toEqual([
      expect.stringContaining("Reading a.pdf"),
      expect.stringContaining("blurry page"),
    ]);
  });

  it("reads the task again while it runs, and stops once it is finished", async () => {
    mount(TaskModal, { props: { task: summary }, global: { stubs } });
    await flushPromises();
    expect(fetchTask).toHaveBeenCalledTimes(1);

    fetchTask.mockResolvedValue(detail({ status: "succeeded", progress: 100, output: { pages: [] } }));
    await vi.advanceTimersByTimeAsync(2000);
    expect(fetchTask).toHaveBeenCalledTimes(2);

    await vi.advanceTimersByTimeAsync(10000);
    expect(fetchTask).toHaveBeenCalledTimes(2);
  });

  it("shows the output and the error of a finished task", async () => {
    fetchTask.mockResolvedValue(
      detail({ status: "failed", error: "RuntimeError: boom", output: { partial: true } }),
    );
    const wrapper = mount(TaskModal, { props: { task: summary }, global: { stubs } });
    await flushPromises();

    expect(wrapper.text()).toContain("RuntimeError: boom");
    expect(wrapper.text()).toContain('"partial": true');
  });

  it("loads nothing while no task is selected", async () => {
    mount(TaskModal, { props: { task: null }, global: { stubs } });
    await flushPromises();

    expect(fetchTask).not.toHaveBeenCalled();
  });
});
