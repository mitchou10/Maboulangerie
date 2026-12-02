import { afterEach, describe, expect, it, vi } from "vitest";

import { useServices } from "./useServices";

describe("useServices", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("exposes the services returned by the backend", async () => {
    const catalogue = [{ name: "OCR", description: "Extraction de texte." }];
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(catalogue), { status: 200 })));

    const { services, fetchServices } = useServices();
    await fetchServices();

    expect(services.value).toEqual(catalogue);
  });

  it("falls back to an empty list when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Network error")));

    const { services, fetchServices } = useServices();
    await fetchServices();

    expect(services.value).toEqual([]);
  });
});
