import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import type { TaskDetail, TaskEmissions } from "@/composables/useTasks";

import TaskConsumption from "./TaskConsumption.vue";

const task = (overrides: Partial<TaskDetail> = {}): TaskDetail => ({
  id: "t1",
  serviceId: "s1",
  serviceName: "OCR",
  taskName: "ocr",
  status: "succeeded",
  progress: 100,
  progressMessage: null,
  error: null,
  createdAt: "2026-12-04T10:00:00Z",
  startedAt: "2026-12-04T10:00:01Z",
  finishedAt: "2026-12-04T10:00:03Z",
  energyKwh: null,
  emissionsKg: null,
  emissionsEstimated: null,
  waitSeconds: null,
  runSeconds: null,
  input: null,
  params: null,
  output: null,
  emissions: null,
  workerInstance: null,
  queue: null,
  ...overrides,
});

const emissions = (overrides: Partial<TaskEmissions> = {}): TaskEmissions => ({
  energyKwh: 2.5e-6,
  emissionsKg: 1.2e-7,
  durationSeconds: 0.8,
  cpuEnergyKwh: 2e-6,
  ramEnergyKwh: 5e-7,
  gpuEnergyKwh: null,
  cpuUtilisationPercent: 91,
  ramPeakBytes: 512 * 1024 ** 2,
  estimated: true,
  countryIsoCode: "FRA",
  ...overrides,
});

const stubs = { DsfrBadge: { props: ["label"], template: "<span class='badge'>{{ label }}</span>" } };
const mountIt = (t: TaskDetail) => mount(TaskConsumption, { props: { task: t }, global: { stubs } });

describe("TaskConsumption", () => {
  it("says a finished task without a measure is not measured, rather than showing zero", () => {
    const wrapper = mountIt(task());

    expect(wrapper.find(".badge").text()).toBe("Non mesurée");
    expect(wrapper.text()).not.toContain("0 Wh");
    expect(wrapper.text()).toContain("Non renseigné"); // no worker known
  });

  it("does not call a task that is still running not measured", () => {
    const wrapper = mountIt(task({ status: "running" }));

    expect(wrapper.find(".badge").text()).toBe("En cours");
  });

  it("shows the energy, the CO2e, the duration and that it is estimated", () => {
    const wrapper = mountIt(task({ emissions: emissions(), workerInstance: "w-1" }));
    const text = wrapper.text();

    expect(text).toContain("Estimée");
    expect(text).toContain("2,5 mWh");
    expect(text).toContain("120 µgCO₂e");
    expect(text).toContain("800 ms");
    expect(text).toContain("91 %");
    expect(text).toContain("512 Mo");
    expect(text).toContain("w-1");
  });

  it("says measured when the energy was read from a counter", () => {
    const wrapper = mountIt(task({ emissions: emissions({ estimated: false }) }));

    expect(wrapper.find(".badge").text()).toBe("Mesurée");
  });

  it("splits the energy between the components that were measured, and hides the others", () => {
    const wrapper = mountIt(task({ emissions: emissions() }));
    const legend = wrapper.find(".split-bar__legend").text();

    expect(legend).toContain("CPU");
    expect(legend).toContain("RAM");
    expect(legend).not.toContain("GPU");
    expect(legend).toContain("80 %");
  });

  it("shows the GPU when it was measured", () => {
    const wrapper = mountIt(task({ emissions: emissions({ gpuEnergyKwh: 1e-6 }) }));

    expect(wrapper.find(".split-bar__legend").text()).toContain("GPU");
  });

  it("hides what the worker did not tell instead of writing zero", () => {
    const wrapper = mountIt(
      task({ emissions: emissions({ cpuUtilisationPercent: null, ramPeakBytes: null, cpuEnergyKwh: null, ramEnergyKwh: null }) }),
    );

    expect(wrapper.text()).not.toContain("Charge CPU");
    expect(wrapper.text()).not.toContain("Pic de mémoire");
    expect(wrapper.find(".split-bar").exists()).toBe(false);
  });

  it("explains what is measured and what is not", () => {
    const wrapper = mountIt(task({ emissions: emissions() }));

    expect(wrapper.text()).toContain("Que mesure-t-on exactement ?");
    expect(wrapper.text()).toContain("distante");
  });
});
