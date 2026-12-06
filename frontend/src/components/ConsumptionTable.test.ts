import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import { noEmissions } from "@/composables/useTaskStats";

import ConsumptionTable, { type ConsumptionRow } from "./ConsumptionTable.vue";

const row = (key: string, energyKwh: number, extra: Partial<ConsumptionRow["emissions"]> = {}): ConsumptionRow => ({
  key,
  label: "OCR",
  code: key,
  total: 10,
  emissions: {
    ...noEmissions(),
    measured: energyKwh > 0 ? 5 : 0,
    energyKwh,
    emissionsKg: energyKwh / 20,
    cpuEnergyKwh: energyKwh,
    averageEnergyKwh: energyKwh / 5,
    averageCpuUtilisationPercent: 80,
    p95RamPeakBytes: 1024 ** 3,
    ...extra,
  },
});

const mountIt = (rows: ConsumptionRow[]) =>
  mount(ConsumptionTable, { props: { rows, caption: "c", firstColumn: "Tâche" } });

describe("ConsumptionTable", () => {
  it("ranks from the most to the least greedy, with the share of the total written out", () => {
    const wrapper = mountIt([row("small", 0.001), row("big", 0.003)]);
    const names = wrapper.findAll("tbody th").map((th) => th.text());

    expect(names).toEqual(["OCR · big", "OCR · small"]);
    expect(wrapper.findAll("tbody tr")[0].text()).toContain("75 % du total");
    expect(wrapper.findAll("tbody tr")[1].text()).toContain("25 % du total");
  });

  it("gives the average per task, what dominates, the CPU load and the typical memory peak", () => {
    const text = mountIt([row("ocr", 0.003)]).find("tbody tr").text();

    expect(text).toContain("600 mWh");
    expect(text).toContain("CPU (100 %)");
    expect(text).toContain("80 %");
    expect(text).toContain("1 Go");
    expect(text).toContain("5 / 10"); // measured of all its tasks
  });

  it("does not claim a component dominates when none takes the half", () => {
    const wrapper = mountIt([row("mixed", 0.003, { cpuEnergyKwh: 0.001, ramEnergyKwh: 0.001, gpuEnergyKwh: 0.001 })]);

    expect(wrapper.find("tbody tr").text()).not.toContain("Domine");
    expect(wrapper.find("tbody tr").text()).not.toMatch(/(CPU|RAM|GPU) \(\d+ %\)/);
  });

  it("leaves out what has no measure, and says so, rather than listing it as zero", () => {
    const wrapper = mountIt([row("ocr", 0.003), row("never", 0)]);

    expect(wrapper.findAll("tbody tr")).toHaveLength(1);
    expect(wrapper.text()).toContain("1 sans aucune tâche mesurée");
  });

  it("says when nothing was measured", () => {
    expect(mountIt([row("never", 0)]).text()).toContain("Aucune tâche mesurée");
  });
});
