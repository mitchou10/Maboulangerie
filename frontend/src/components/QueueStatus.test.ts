import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import type { QueueState } from "@/composables/useQueues";

import QueueStatus from "./QueueStatus.vue";

const queue = (overrides: Partial<QueueState> = {}): QueueState => ({
  serviceId: "s1",
  serviceName: "OCR",
  pending: 0,
  running: 0,
  oldestPendingAgeSeconds: null,
  workers: 1,
  concurrency: 1,
  stalled: false,
  stalledRunning: 0,
  ...overrides,
});

const mountIt = (q: QueueState | undefined) => mount(QueueStatus, { props: { queue: q } });

describe("QueueStatus", () => {
  it("says in words what waits, what runs and how many workers answer", () => {
    const text = mountIt(
      queue({ pending: 4, running: 2, workers: 2, concurrency: 6, oldestPendingAgeSeconds: 125 }),
    ).text();

    expect(text).toContain("4 en attente");
    expect(text).toContain("2 en cours");
    expect(text).toContain("2 workers actifs");
    expect(text).toContain("La plus ancienne attend depuis 2 min 05 s");
    expect(text).toContain("6 tâches à la fois au plus");
  });

  it("does not talk of an oldest task when nothing waits", () => {
    expect(mountIt(queue()).text()).not.toContain("La plus ancienne");
  });

  it("warns, in words and as an alert, when tasks wait and no worker is active", () => {
    const wrapper = mountIt(queue({ pending: 3, workers: 0, concurrency: 0 }));

    expect(wrapper.find("[role='alert']").text()).toContain("Aucun worker actif");
    expect(wrapper.text()).toContain("rien ne se passera tant qu'un worker n'est pas démarré");
    expect(wrapper.text()).toContain("0 worker actif");
  });

  it("does not warn about a service that has no worker but nothing to do", () => {
    expect(mountIt(queue({ pending: 0, workers: 0 })).find("[role='alert']").exists()).toBe(false);
  });

  it("flags tasks that are probably stuck, with a short explanation", () => {
    const text = mountIt(queue({ running: 2, stalled: true, stalledRunning: 2 })).text();

    expect(text).toContain("Probablement bloquée");
    expect(text).toContain("2 tâches tournent depuis bien plus longtemps que d'habitude");
  });

  it("renders nothing without a queue", () => {
    expect(mountIt(undefined).html()).toBe("<!--v-if-->");
  });
});
