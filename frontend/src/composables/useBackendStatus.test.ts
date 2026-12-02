import { afterEach, describe, expect, it, vi } from "vitest";

import { useBackendStatus } from "./useBackendStatus";

describe("useBackendStatus", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("reports healthy with the backend's version on success", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "ok", version: "1.2.3" }), { status: 200 })),
    );

    const { checked, healthy, version, check } = useBackendStatus();
    await check();

    expect(checked.value).toBe(true);
    expect(healthy.value).toBe(true);
    expect(version.value).toBe("1.2.3");
  });

  it("reports unhealthy with no version when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Network error")));

    const { checked, healthy, version, check } = useBackendStatus();
    await check();

    expect(checked.value).toBe(true);
    expect(healthy.value).toBe(false);
    expect(version.value).toBeNull();
  });
});
