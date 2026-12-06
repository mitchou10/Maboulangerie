import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import { type TaskStats, noEmissions } from "@/composables/useTaskStats";

import TasksDashboardPage from "./TasksDashboardPage.vue";

const isAdmin = ref(false);
const fetchTaskStats = vi.fn();

vi.mock("@/composables/useAuth", () => ({ useAuth: () => ({ isAdmin }) }));
vi.mock("@/composables/useTaskStats", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/composables/useTaskStats")>()),
  fetchTaskStats: (...args: unknown[]) => fetchTaskStats(...args),
}));

const stats = (overrides: Partial<TaskStats> = {}): TaskStats => ({
  days: 7,
  total: 10,
  byStatus: { pending: 0, running: 0, succeeded: 7, failed: 3 },
  successRate: 0.7,
  averageDurationSeconds: 2.5,
  p95DurationSeconds: 4,
  emissions: noEmissions(),
  timeline: [
    { day: "2026-12-03", total: 4, succeeded: 3, failed: 1, energyKwh: 0, emissionsKg: 0 },
    { day: "2026-12-04", total: 6, succeeded: 4, failed: 2, energyKwh: 0, emissionsKg: 0 },
  ],
  services: [
    {
      serviceId: "s1",
      serviceName: "OCR",
      total: 10,
      succeeded: 7,
      running: 0,
      failed: 3,
      averageDurationSeconds: 2.5,
      p95DurationSeconds: 4,
      emissions: noEmissions(),
    },
  ],
  tasks: [
    {
      serviceId: "s1",
      serviceName: "OCR",
      taskName: "ocr",
      total: 8,
      succeeded: 6,
      failed: 2,
      inProgress: 0,
      errorRate: 0.25,
      averageDurationSeconds: 2.5,
      p95DurationSeconds: 4,
      maxDurationSeconds: 5,
      lastUsedAt: new Date().toISOString(),
      emissions: noEmissions(),
    },
    {
      serviceId: "s1",
      serviceName: "OCR",
      taskName: "classify",
      total: 2,
      succeeded: 1,
      failed: 1,
      inProgress: 0,
      errorRate: 0.5,
      averageDurationSeconds: null,
      p95DurationSeconds: null,
      maxDurationSeconds: null,
      lastUsedAt: new Date().toISOString(),
      emissions: noEmissions(),
    },
  ],
  recentFailures: [
    {
      id: "t1",
      serviceId: "s1",
      serviceName: "OCR",
      taskName: "ocr",
      status: "failed",
      progress: 30,
      progressMessage: null,
      error: "RuntimeError: boom",
      createdAt: "2026-12-04T10:00:00Z",
      startedAt: null,
      finishedAt: "2026-12-04T10:00:03Z",
      energyKwh: null,
      emissionsKg: null,
      emissionsEstimated: null,
    },
  ],
  ...overrides,
});

const stubs = {
  TasksNav: true,
  TaskStatusBadge: true,
  TaskModal: { props: ["task"], template: "<div class='modal'>{{ task ? task.id : '' }}</div>" },
  DsfrSelect: {
    props: ["modelValue", "options", "label"],
    emits: ["update:modelValue"],
    template:
      "<select :class='label' :value='modelValue' @change='$emit(\"update:modelValue\", $event.target.value)'><option v-for='o in options' :key='o.value' :value='o.value'>{{ o.text }}</option></select>",
  },
};

describe("TasksDashboardPage", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    isAdmin.value = false;
    fetchTaskStats.mockReset().mockResolvedValue(stats());
  });
  afterEach(() => vi.useRealTimers());

  it("shows the key figures", async () => {
    const wrapper = mount(TasksDashboardPage, { global: { stubs } });
    await flushPromises();

    expect(fetchTaskStats).toHaveBeenCalledWith(7, "mine");
    const tiles = wrapper.find(".dashboard__tiles").text();
    expect(tiles).toContain("10");
    expect(tiles).toContain("70 %");
    expect(tiles).toContain("2,5 s");
    expect(tiles).toContain("p95 4,0 s");
  });

  it("tells how each task of each service was used: count, time, errors", async () => {
    const wrapper = mount(TasksDashboardPage, { global: { stubs } });
    await flushPromises();

    const rows = wrapper.findAll("table")[0].findAll("tbody tr");
    expect(rows).toHaveLength(2);
    const [ocr, classify] = rows.map((row) => row.findAll("th, td").map((c) => c.text()));
    expect(ocr.slice(0, 7)).toEqual(["OCR · ocr", "8", "6", "2", "25 %", "2,5 s", "4,0 s"]);
    expect(ocr[7]).toBe("5,0 s");
    // Nothing to measure for a task whose runs have no duration yet.
    expect(classify.slice(0, 8)).toEqual(["OCR · classify", "2", "1", "1", "50 %", "—", "—", "—"]);
  });

  it("tells how each service is doing, and lists the latest failures", async () => {
    const wrapper = mount(TasksDashboardPage, { global: { stubs } });
    await flushPromises();

    const service = wrapper.findAll("table")[1].findAll("tbody tr")[0].findAll("th, td");
    expect(service.map((c) => c.text()).slice(0, 4)).toEqual(["OCR", "10", "7", "3"]);
    expect(wrapper.text()).toContain("RuntimeError: boom");
  });

  it("draws one bar per day", async () => {
    const wrapper = mount(TasksDashboardPage, { global: { stubs } });
    await flushPromises();

    expect(wrapper.findAll(".dashboard__day")).toHaveLength(2);
    expect(wrapper.findAll(".dashboard__count").map((c) => c.text())).toEqual(["4", "6"]);
  });

  it("opens the detail and logs of a failed task", async () => {
    const wrapper = mount(TasksDashboardPage, { global: { stubs } });
    await flushPromises();

    await wrapper.find(".dashboard__failure").trigger("click");

    expect(wrapper.find(".modal").text()).toBe("t1");
  });

  it("reloads for another period, and only an admin can look at everyone's tasks", async () => {
    const wrapper = mount(TasksDashboardPage, { global: { stubs } });
    await flushPromises();
    expect(wrapper.find(".Périmètre").exists()).toBe(false);

    await wrapper.find(".Période").setValue("30");
    await flushPromises();
    expect(fetchTaskStats).toHaveBeenLastCalledWith(30, "mine");

    isAdmin.value = true;
    const admin = mount(TasksDashboardPage, { global: { stubs } });
    await flushPromises();
    await admin.find(".Périmètre").setValue("all");
    await flushPromises();
    expect(fetchTaskStats).toHaveBeenLastCalledWith(7, "all");
  });

  it("keeps reading while tasks run, then stops", async () => {
    fetchTaskStats.mockResolvedValue(
      stats({ byStatus: { pending: 0, running: 2, succeeded: 5, failed: 0 } }),
    );
    mount(TasksDashboardPage, { global: { stubs } });
    await flushPromises();
    expect(fetchTaskStats).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(5000);
    expect(fetchTaskStats).toHaveBeenCalledTimes(2);

    fetchTaskStats.mockResolvedValue(stats());
    await vi.advanceTimersByTimeAsync(5000);
    await vi.advanceTimersByTimeAsync(20000);
    expect(fetchTaskStats).toHaveBeenCalledTimes(3);
  });

  it("says when there is nothing", async () => {
    fetchTaskStats.mockResolvedValue(
      stats({ total: 0, tasks: [], services: [], recentFailures: [], successRate: null }),
    );
    const wrapper = mount(TasksDashboardPage, { global: { stubs } });
    await flushPromises();

    expect(wrapper.text()).toContain("Aucune tâche sur cette période");
  });

  describe("consumption", () => {
    const measured = (energyKwh: number, measuredCount: number) => ({
      ...noEmissions(),
      measured: measuredCount,
      estimated: measuredCount,
      energyKwh,
      emissionsKg: energyKwh / 20,
      cpuEnergyKwh: energyKwh,
      averageEnergyKwh: energyKwh / measuredCount,
      averageEmissionsKg: energyKwh / 20 / measuredCount,
      averageCpuUtilisationPercent: 70,
      p95RamPeakBytes: 2 * 1024 ** 3,
    });

    const withConsumption = () => {
      const base = stats();
      return stats({
        emissions: measured(0.004, 8),
        timeline: base.timeline.map((d, i) => ({ ...d, energyKwh: 0.002 * (i + 1), emissionsKg: 0.0001 * (i + 1) })),
        services: [{ ...base.services[0], emissions: measured(0.004, 8) }],
        tasks: [
          { ...base.tasks[0], emissions: measured(0.001, 3) },
          { ...base.tasks[1], emissions: measured(0.003, 5) },
        ],
      });
    };

    it("gives the totals of the period and how many of the finished tasks were measured", async () => {
      fetchTaskStats.mockResolvedValue(withConsumption());
      const wrapper = mount(TasksDashboardPage, { global: { stubs } });
      await flushPromises();

      const text = wrapper.find("#consumption-title").element.parentElement!.textContent!.replace(/\s+/g, " ");
      expect(text).toContain("4 Wh");
      expect(text).toContain("200 mgCO₂e");
      expect(text).toContain("80 % des tâches terminées sont mesurées (8 sur 10)");
      expect(text).toContain("8 sur 8 estimées");
    });

    it("ranks the tasks by consumption and draws the emissions of each day with a text alternative", async () => {
      fetchTaskStats.mockResolvedValue(withConsumption());
      const wrapper = mount(TasksDashboardPage, { global: { stubs } });
      await flushPromises();

      const ranked = wrapper.findAll(".consumption__table")[0].findAll("tbody th").map((th) => th.text());
      expect(ranked).toEqual(["OCR · classify", "OCR · ocr"]);
      expect(wrapper.findAll(".dashboard__segment--co2")).toHaveLength(2);
      expect(wrapper.text()).toContain("Voir les valeurs jour par jour");
    });

    it("says nothing was measured instead of showing zeros", async () => {
      const wrapper = mount(TasksDashboardPage, { global: { stubs } });
      await flushPromises();

      expect(wrapper.text()).toContain("Aucune tâche mesurée sur cette période");
      expect(wrapper.find(".consumption__table").exists()).toBe(false);
    });

    it("reminds that these are orders of magnitude", async () => {
      fetchTaskStats.mockResolvedValue(withConsumption());
      const wrapper = mount(TasksDashboardPage, { global: { stubs } });
      await flushPromises();

      expect(wrapper.text()).toContain("ordres de grandeur");
    });
  });
});
