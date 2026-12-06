import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import type { Task } from "@/composables/useTasks";

import TaskCardGrid from "./TaskCardGrid.vue";

const task = (overrides: Partial<Task> = {}): Task => ({
  id: "t1",
  serviceId: "s1",
  serviceName: "OCR",
  taskName: "ocr",
  status: "running",
  progress: 40,
  progressMessage: "Page 1/3",
  error: null,
  createdAt: new Date().toISOString(),
  startedAt: null,
  finishedAt: null,
  energyKwh: null,
  emissionsKg: null,
  emissionsEstimated: null,
  waitSeconds: null,
  runSeconds: null,
  ...overrides,
});

const stubs = { TaskStatusBadge: { props: ["status"], template: "<span class='status'>{{ status }}</span>" } };

describe("TaskCardGrid", () => {
  it("shows the service and task, the state and the progress of each task", () => {
    const wrapper = mount(TaskCardGrid, { props: { tasks: [task()] }, global: { stubs } });

    expect(wrapper.text()).toContain("OCR · ocr");
    expect(wrapper.find(".status").text()).toBe("running");
    expect(wrapper.find("progress").attributes("value")).toBe("40");
    expect(wrapper.text()).toContain("40 % — Page 1/3");
    expect(wrapper.text()).toContain("Créée");
  });

  it("shows the duration of a finished task", () => {
    const wrapper = mount(TaskCardGrid, {
      props: {
        tasks: [
          task({
            status: "succeeded",
            progress: 100,
            startedAt: "2026-12-04T10:00:00Z",
            finishedAt: "2026-12-04T10:03:05Z",
          }),
        ],
      },
      global: { stubs },
    });

    expect(wrapper.text()).toContain("durée 3 min 05 s");
  });

  it("shows why a task failed", () => {
    const wrapper = mount(TaskCardGrid, {
      props: { tasks: [task({ status: "failed", error: "RuntimeError: boom" })] },
      global: { stubs },
    });

    expect(wrapper.text()).toContain("RuntimeError: boom");
  });

  it("emits the task that is clicked", async () => {
    const wrapper = mount(TaskCardGrid, {
      props: { tasks: [task({ id: "a" }), task({ id: "b" })] },
      global: { stubs },
    });

    await wrapper.findAll("button")[1].trigger("click");

    expect((wrapper.emitted("select")![0][0] as Task).id).toBe("b");
  });

  it("shows the consumption of a measured task, marked as an estimate when it is one", () => {
    const wrapper = mount(TaskCardGrid, {
      props: {
        tasks: [task({ status: "succeeded", energyKwh: 2.5e-6, emissionsKg: 1.2e-7, emissionsEstimated: true })],
      },
      global: { stubs },
    });

    expect(wrapper.text()).toContain("≈ 2,5 mWh");
    expect(wrapper.text()).toContain("120 µgCO₂e");
  });

  it("shows nothing about the consumption of a task that was not measured", () => {
    const wrapper = mount(TaskCardGrid, { props: { tasks: [task()] }, global: { stubs } });

    expect(wrapper.text()).not.toContain("Wh");
  });
});
