import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Task } from "@/composables/useTasks";

import ServiceTasksPanel from "./ServiceTasksPanel.vue";

const task = (id: string, overrides: Partial<Task> = {}): Task => ({
  id,
  serviceId: "s1",
  serviceName: "OCR",
  taskName: "ocr",
  status: "succeeded",
  progress: 100,
  progressMessage: null,
  error: null,
  createdAt: new Date().toISOString(),
  startedAt: "2026-12-04T10:00:00Z",
  finishedAt: "2026-12-04T10:00:03Z",
  energyKwh: null,
  emissionsKg: null,
  emissionsEstimated: null,
  waitSeconds: null,
  runSeconds: null,
  ...overrides,
});

const listTasks = vi.fn();

vi.mock("@/composables/useTasks", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/composables/useTasks")>()),
  useTasks: () => ({ listTasks }),
}));

const stubs = {
  TaskStatusBadge: { props: ["status"], template: "<span class='status'>{{ status }}</span>" },
  PaginationBar: true,
  DsfrSelect: {
    props: ["modelValue", "options", "label"],
    emits: ["update:modelValue"],
    template:
      "<select :class='label' :value='modelValue' @change='$emit(\"update:modelValue\", $event.target.value)'><option v-for='o in options' :key='o.value' :value='o.value'>{{ o.text }}</option></select>",
  },
};

const mountPanel = () =>
  mount(ServiceTasksPanel, {
    props: { serviceId: "s1", taskNames: ["ocr", "classify"] },
    global: { stubs },
  });

describe("ServiceTasksPanel", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    listTasks.mockReset().mockResolvedValue({ items: [task("a")], total: 1 });
  });
  afterEach(() => vi.useRealTimers());

  it("lists the runs of the service, whoever asked, a short page at a time", async () => {
    const wrapper = mountPanel();
    await flushPromises();

    expect(listTasks).toHaveBeenCalledWith(
      0,
      { scope: "all", serviceId: "s1", taskName: "", status: "" },
      6,
    );
    expect(wrapper.find(".status").text()).toBe("succeeded");
    expect(wrapper.text()).toContain("ocr");
    expect(wrapper.text()).toContain("3 s");
  });

  it("filters by task and by state, going back to the first page", async () => {
    const wrapper = mountPanel();
    await flushPromises();
    expect(wrapper.find(".Tâche").findAll("option").map((o) => o.text())).toEqual([
      "Toutes les tâches",
      "ocr",
      "classify",
    ]);

    await wrapper.find(".Tâche").setValue("classify");
    await flushPromises();
    await wrapper.find(".État").setValue("failed");
    await flushPromises();

    expect(listTasks).toHaveBeenLastCalledWith(
      0,
      { scope: "all", serviceId: "s1", taskName: "classify", status: "failed" },
      6,
    );
  });

  it("emits the run that is clicked", async () => {
    const wrapper = mountPanel();
    await flushPromises();

    await wrapper.find(".service-tasks__item").trigger("click");

    expect((wrapper.emitted("select")![0][0] as Task).id).toBe("a");
  });

  it("shows why a run failed", async () => {
    listTasks.mockResolvedValue({
      items: [task("a", { status: "failed", error: "RuntimeError: boom" })],
      total: 1,
    });
    const wrapper = mountPanel();
    await flushPromises();

    expect(wrapper.text()).toContain("RuntimeError: boom");
  });

  it("keeps reading while a run is not finished, then stops", async () => {
    listTasks.mockResolvedValue({ items: [task("a", { status: "running", progress: 30 })], total: 1 });
    mountPanel();
    await flushPromises();
    await vi.advanceTimersByTimeAsync(3000);
    expect(listTasks).toHaveBeenCalledTimes(2);

    listTasks.mockResolvedValue({ items: [task("a")], total: 1 });
    await vi.advanceTimersByTimeAsync(3000);
    await vi.advanceTimersByTimeAsync(20000);
    expect(listTasks).toHaveBeenCalledTimes(3);
  });

  it("says when the service has not run anything, or nothing matches", async () => {
    listTasks.mockResolvedValue({ items: [], total: 0 });
    const wrapper = mountPanel();
    await flushPromises();
    expect(wrapper.text()).toContain("n'a encore exécuté aucune tâche");

    await wrapper.find(".État").setValue("failed");
    await flushPromises();
    expect(wrapper.text()).toContain("Aucune tâche avec ces critères");
  });
});
