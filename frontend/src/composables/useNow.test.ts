import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref } from "vue";

import { useNow } from "./useNow";

function setVisibility(state: "visible" | "hidden") {
  Object.defineProperty(document, "visibilityState", { value: state, configurable: true });
  document.dispatchEvent(new Event("visibilitychange"));
}

function harness(enabled: { value: boolean }) {
  let now!: ReturnType<typeof useNow>;
  const wrapper = mount(
    defineComponent({
      setup() {
        now = useNow(() => enabled.value);
        return () => h("div");
      },
    }),
  );
  return { wrapper, now: () => now.value };
}

describe("useNow", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-04T10:00:00Z"));
    setVisibility("visible");
  });
  afterEach(() => vi.useRealTimers());

  it("goes on every second while it is wanted", async () => {
    const { wrapper, now } = harness(ref(true));
    const start = now();

    await vi.advanceTimersByTimeAsync(3000);

    expect(now() - start).toBe(3000);
    wrapper.unmount();
  });

  it("stands still when it is not wanted, and when the tab is hidden", async () => {
    const enabled = ref(false);
    const { wrapper, now } = harness(enabled);
    const start = now();
    await vi.advanceTimersByTimeAsync(5000);
    expect(now()).toBe(start);

    enabled.value = true;
    await vi.advanceTimersByTimeAsync(2000);
    const running = now();
    expect(running).toBeGreaterThan(start);

    setVisibility("hidden");
    await vi.advanceTimersByTimeAsync(5000);
    expect(now()).toBe(running);
    wrapper.unmount();
  });
});
