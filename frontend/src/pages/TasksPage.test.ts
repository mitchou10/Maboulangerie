import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import TasksPage from "./TasksPage.vue";

const task = (id: string, status: string) => ({
  id,
  serviceId: "s1",
  serviceName: "OCR",
  taskName: "ocr",
  status,
  progress: 10,
  progressMessage: null,
  error: null,
  createdAt: "2026-12-04T10:00:00Z",
  startedAt: null,
  finishedAt: null,
});

const tasks = ref([task("a", "running")]);
const total = ref(1);
const fetchTasks = vi.fn().mockResolvedValue(undefined);

vi.mock("@/composables/useTasks", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/composables/useTasks")>()),
  useTasks: () => ({ tasks, total, loading: ref(false), fetchTasks }),
}));

const stubs = {
  TaskCardGrid: {
    props: ["tasks"],
    emits: ["select"],
    template:
      "<div class='grid'><button v-for='t in tasks' :key='t.id' class='card' @click=\"$emit('select', t)\">{{ t.id }}</button></div>",
  },
  TaskModal: { props: ["task"], template: "<div class='modal'>{{ task ? task.id : '' }}</div>" },
  PaginationBar: true,
  TasksNav: true,
  DsfrSelect: {
    props: ["modelValue", "options"],
    emits: ["update:modelValue"],
    template:
      "<select class='filter' :value='modelValue' @change='$emit(\"update:modelValue\", $event.target.value)'><option v-for='o in options' :key='o.value' :value='o.value'>{{ o.text }}</option></select>",
  },
};

describe("TasksPage", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    fetchTasks.mockClear();
    tasks.value = [task("a", "running")];
  });
  afterEach(() => vi.useRealTimers());

  it("loads the first page of tasks", async () => {
    mount(TasksPage, { global: { stubs } });
    await flushPromises();

    expect(fetchTasks).toHaveBeenCalledWith(0, "", false);
  });

  it("filters by state and goes back to the first page", async () => {
    const wrapper = mount(TasksPage, { global: { stubs } });
    await flushPromises();
    fetchTasks.mockClear();

    await wrapper.find(".filter").setValue("failed");
    await flushPromises();

    expect(fetchTasks).toHaveBeenCalledWith(0, "failed", false);
  });

  it("opens the detail of the task that is clicked", async () => {
    const wrapper = mount(TasksPage, { global: { stubs } });
    await flushPromises();

    expect(wrapper.find(".modal").text()).toBe("");
    await wrapper.find(".card").trigger("click");

    expect(wrapper.find(".modal").text()).toBe("a");
  });

  it("keeps reading the list while a task is not finished, then stops", async () => {
    mount(TasksPage, { global: { stubs } });
    await flushPromises();
    fetchTasks.mockClear();

    await vi.advanceTimersByTimeAsync(3000);
    expect(fetchTasks).toHaveBeenCalledWith(0, "", true); // quietly: no "Chargement…"

    // Nothing changed between two reads: it slows down, and it stops once everything is finished.
    tasks.value = [task("a", "succeeded")];
    await vi.advanceTimersByTimeAsync(20000);
    fetchTasks.mockClear();
    await vi.advanceTimersByTimeAsync(60000);
    expect(fetchTasks).not.toHaveBeenCalled();
  });

  it("says when there is nothing", async () => {
    tasks.value = [];
    const wrapper = mount(TasksPage, { global: { stubs } });
    await flushPromises();

    expect(wrapper.text()).toContain("Aucune tâche pour l'instant");
  });
});
