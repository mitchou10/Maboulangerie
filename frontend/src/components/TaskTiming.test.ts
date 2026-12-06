import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { TaskDetail, TaskQueueInfo } from "@/composables/useTasks";

import TaskTiming from "./TaskTiming.vue";

const NOW = new Date("2026-12-04T10:00:30Z");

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
  startedAt: "2026-12-04T10:00:05Z",
  finishedAt: "2026-12-04T10:00:12Z",
  energyKwh: null,
  emissionsKg: null,
  emissionsEstimated: null,
  waitSeconds: 5,
  runSeconds: 7,
  input: null,
  params: null,
  output: null,
  emissions: null,
  workerInstance: null,
  queue: null,
  ...overrides,
});

const queue = (overrides: Partial<TaskQueueInfo> = {}): TaskQueueInfo => ({
  position: null,
  length: null,
  etaLowSeconds: null,
  etaHighSeconds: null,
  longerThanUsual: false,
  ...overrides,
});

const stubs = { DsfrBadge: { props: ["label"], template: "<span class='badge'>{{ label }}</span>" } };
const mountIt = (t: TaskDetail) => mount(TaskTiming, { props: { task: t }, global: { stubs } });
const facts = (wrapper: ReturnType<typeof mountIt>) =>
  wrapper.findAll(".task-timing__facts > div").map((d) => d.find("dd").text());

describe("TaskTiming", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(NOW);
  });
  afterEach(() => vi.useRealTimers());

  it("separates the wait from the run, and says what each one means", () => {
    const wrapper = mountIt(task());

    expect(facts(wrapper)).toEqual(["5,0 s", "7,0 s"]);
    expect(wrapper.text()).toContain("De la création au vrai démarrage dans un worker");
    expect(wrapper.text()).toContain("Du démarrage à la fin du traitement");
  });

  it("writes a dash, not zero, for what does not exist yet", () => {
    const wrapper = mountIt(
      task({ status: "failed", startedAt: null, finishedAt: null, waitSeconds: null, runSeconds: null }),
    );

    expect(facts(wrapper)).toEqual(["—", "—"]);
  });

  it("makes the wait of a pending task go on, in the browser, without any request", async () => {
    const wrapper = mountIt(
      task({ status: "pending", startedAt: null, finishedAt: null, waitSeconds: null, runSeconds: null }),
    );
    expect(facts(wrapper)[0]).toBe("30,0 s");

    await vi.advanceTimersByTimeAsync(5000);

    expect(facts(wrapper)[0]).toBe("35,0 s");
    expect(facts(wrapper)[1]).toBe("—");
    wrapper.unmount();
  });

  it("makes the run of a running task go on while its wait stays fixed", async () => {
    const wrapper = mountIt(
      task({ status: "running", finishedAt: null, runSeconds: null, waitSeconds: 5 }),
    );
    expect(facts(wrapper)).toEqual(["5,0 s", "25,0 s"]);

    await vi.advanceTimersByTimeAsync(3000);

    expect(facts(wrapper)).toEqual(["5,0 s", "28,0 s"]);
    wrapper.unmount();
  });

  it("stops the clock once the task is finished", async () => {
    const wrapper = mountIt(task());
    await vi.advanceTimersByTimeAsync(10_000);

    expect(facts(wrapper)).toEqual(["5,0 s", "7,0 s"]);
  });

  it("says about which place a waiting task has in the line of its service", () => {
    const wrapper = mountIt(
      task({ status: "pending", queue: queue({ position: 3, length: 12 }) }),
    );

    expect(wrapper.text()).toContain("Environ la 3ᵉ sur 12 dans la file du service");
    wrapper.unmount();
  });

  it("says when it is the next one", () => {
    const wrapper = mountIt(task({ status: "pending", queue: queue({ position: 1, length: 4 }) }));

    expect(wrapper.text()).toContain("La prochaine du service");
    wrapper.unmount();
  });

  it("gives the time left as a range, never as a promise", () => {
    const wrapper = mountIt(
      task({ status: "pending", queue: queue({ position: 2, length: 3, etaLowSeconds: 20, etaHighSeconds: 60 }) }),
    );

    expect(wrapper.text()).toContain("entre 20 s et 1 min");
    expect(wrapper.text()).toContain("pas une promesse");
    wrapper.unmount();
  });

  it("says the estimate is not available rather than inventing one", () => {
    const wrapper = mountIt(task({ status: "running", queue: queue() }));

    expect(wrapper.text()).toContain("Estimation indisponible");
    expect(wrapper.text()).not.toContain("Temps restant");
    wrapper.unmount();
  });

  it("flags a task that lasts longer than usual instead of giving a time left", () => {
    const wrapper = mountIt(
      task({ status: "running", queue: queue({ longerThanUsual: true }) }),
    );

    expect(wrapper.text()).toContain("Plus long que d'habitude");
    expect(wrapper.text()).not.toContain("Temps restant");
    wrapper.unmount();
  });

  it("shows no estimate for a task that is finished", () => {
    const wrapper = mountIt(task());

    expect(wrapper.text()).not.toContain("Estimation");
    expect(wrapper.text()).not.toContain("Temps restant");
  });

  it("announces the state and the place politely, never the seconds that go by", async () => {
    const wrapper = mountIt(
      task({ status: "pending", queue: queue({ position: 2, length: 5 }) }),
    );
    const live = wrapper.find("[aria-live='polite']");
    const before = live.text();

    await vi.advanceTimersByTimeAsync(5000);

    expect(before).toBe("La tâche est en attente. Environ la 2ᵉ sur 5 dans la file du service.");
    expect(live.text()).toBe(before);
    wrapper.unmount();
  });
});
