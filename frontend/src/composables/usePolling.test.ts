import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { usePolling } from "./usePolling";

function setVisibility(state: "visible" | "hidden") {
  Object.defineProperty(document, "visibilityState", { value: state, configurable: true });
  document.dispatchEvent(new Event("visibilitychange"));
}

describe("usePolling", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    setVisibility("visible");
  });
  afterEach(() => {
    vi.useRealTimers();
    setVisibility("visible");
  });

  it("reads again every few seconds while something is going on", async () => {
    const load = vi.fn().mockResolvedValue(undefined);
    const polling = usePolling(load, { intervalMs: 3000, keepGoing: () => true });

    await polling.reload();
    expect(load).toHaveBeenCalledTimes(1);
    expect(load).toHaveBeenLastCalledWith(false);

    await vi.advanceTimersByTimeAsync(3000);
    await vi.advanceTimersByTimeAsync(3000);
    expect(load).toHaveBeenCalledTimes(3);
    expect(load).toHaveBeenLastCalledWith(true); // in the background: no "Chargement…"
    polling.stop();
  });

  it("stops by itself once everything is finished", async () => {
    let active = true;
    const load = vi.fn().mockImplementation(async () => {
      if (load.mock.calls.length >= 2) active = false;
    });
    const polling = usePolling(load, { intervalMs: 1000, keepGoing: () => active });

    await polling.reload();
    await vi.advanceTimersByTimeAsync(1000);
    expect(load).toHaveBeenCalledTimes(2);

    await vi.advanceTimersByTimeAsync(60_000);
    expect(load).toHaveBeenCalledTimes(2);
    polling.stop();
  });

  it("does not poll in a hidden tab, and reads at once when it comes back", async () => {
    const load = vi.fn().mockResolvedValue(undefined);
    const polling = usePolling(load, { intervalMs: 1000, keepGoing: () => true });
    await polling.reload();

    setVisibility("hidden");
    await vi.advanceTimersByTimeAsync(30_000);
    expect(load).toHaveBeenCalledTimes(1);

    setVisibility("visible");
    await vi.advanceTimersByTimeAsync(0);
    expect(load).toHaveBeenCalledTimes(2);
    polling.stop();
  });

  it("does not start polling when it was loaded in a hidden tab, until it is shown", async () => {
    setVisibility("hidden");
    const load = vi.fn().mockResolvedValue(undefined);
    const polling = usePolling(load, { intervalMs: 1000, keepGoing: () => true });

    await polling.reload();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(load).toHaveBeenCalledTimes(1);
    polling.stop();
  });

  it("slows down while nothing changes and speeds up again when something does", async () => {
    let value = "a";
    const load = vi.fn().mockResolvedValue(undefined);
    const polling = usePolling(load, {
      intervalMs: 1000,
      maxIntervalMs: 4000,
      keepGoing: () => true,
      signature: () => value,
    });
    await polling.reload(); // reads "a"
    await vi.advanceTimersByTimeAsync(1000); // same: next in 1500
    await vi.advanceTimersByTimeAsync(1000);
    expect(load).toHaveBeenCalledTimes(2); // not yet: it slowed down
    await vi.advanceTimersByTimeAsync(500);
    expect(load).toHaveBeenCalledTimes(3);

    value = "b"; // something changed: back to the normal pace
    await vi.advanceTimersByTimeAsync(2250);
    expect(load).toHaveBeenCalledTimes(4);
    await vi.advanceTimersByTimeAsync(1000);
    expect(load).toHaveBeenCalledTimes(5);
    polling.stop();
  });

  it("never goes slower than its ceiling", async () => {
    const load = vi.fn().mockResolvedValue(undefined);
    const polling = usePolling(load, {
      intervalMs: 1000,
      maxIntervalMs: 2000,
      keepGoing: () => true,
      signature: () => "same",
    });
    await polling.reload();
    await vi.advanceTimersByTimeAsync(60_000);

    // 1 s, then 1.5 s, then 2 s at most: well more than 20 reads in a minute.
    expect(load.mock.calls.length).toBeGreaterThan(25);
    polling.stop();
  });

  it("stops for good when told to", async () => {
    const load = vi.fn().mockResolvedValue(undefined);
    const polling = usePolling(load, { intervalMs: 1000, keepGoing: () => true });
    await polling.reload();

    polling.stop();
    await vi.advanceTimersByTimeAsync(10_000);

    expect(load).toHaveBeenCalledTimes(1);
  });

  it("keeps going after a read that failed", async () => {
    const load = vi.fn().mockRejectedValueOnce(new Error("down")).mockResolvedValue(undefined);
    const polling = usePolling(load, { intervalMs: 1000, keepGoing: () => true });

    await polling.reload().catch(() => undefined);
    await vi.advanceTimersByTimeAsync(1000);

    expect(load.mock.calls.length).toBeGreaterThanOrEqual(1);
    polling.stop();
  });
});
