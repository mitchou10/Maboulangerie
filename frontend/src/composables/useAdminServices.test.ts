import { afterEach, describe, expect, it, vi } from "vitest";

import { useAdminServices } from "./useAdminServices";

const rawService = (overrides: Record<string, unknown> = {}) => ({
  id: "s1",
  name: "OCR",
  description: "texte",
  queue: "ocr",
  type: "simple",
  tasks: [
    {
      name: "read",
      description: "Lit",
      input_schema: { type: "object" },
      params_schema: null,
      output_schema: null,
    },
  ],
  alive_instances: 1,
  silent_instances: 2,
  status: "degraded",
  registered_at: "2026-12-03T10:00:00Z",
  last_seen_at: "2026-12-03T10:05:00Z",
  created_at: "2026-12-01T00:00:00Z",
  ...overrides,
});

function stubFetch(body: unknown, status = 200) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("useAdminServices", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("maps the tasks a service declares, with their schemas", async () => {
    stubFetch({ items: [rawService()], total: 1, limit: 12, offset: 0 });

    const { services, fetchServices } = useAdminServices();
    await fetchServices(0);

    expect(services.value[0].tasks).toEqual([
      {
        name: "read",
        description: "Lit",
        inputSchema: { type: "object" },
        paramsSchema: null,
        outputSchema: null,
      },
    ]);
  });

  it("maps services and keeps the total of the page request", async () => {
    const fetchMock = stubFetch({ items: [rawService()], total: 13, limit: 12, offset: 12 });

    const { services, total, fetchServices } = useAdminServices();
    await fetchServices(1);

    expect(fetchMock.mock.calls[0][0]).toBe("/api/admin/services?limit=12&offset=12");
    expect(total.value).toBe(13);
    expect(services.value[0]).toMatchObject({
      name: "OCR",
      aliveInstances: 1,
      silentInstances: 2,
      status: "degraded",
    });
  });

  it("re-reads one service so its status follows its instances", async () => {
    stubFetch({ items: [rawService()], total: 1 });
    const { services, fetchServices, refreshService } = useAdminServices();
    await fetchServices();
    stubFetch(rawService({ silent_instances: 0, status: "healthy" }));

    await refreshService("s1");

    expect(services.value[0].status).toBe("healthy");
    expect(services.value[0].silentInstances).toBe(0);
  });

  it("returns the full key when creating one, and only then", async () => {
    const fetchMock = stubFetch({
      id: "k1",
      label: "prod",
      service_name: "OCR",
      prefix: "mbk_abc123",
      created_at: "2026-12-03T10:00:00Z",
      last_used_at: null,
      revoked_at: null,
      key: "mbk_abc123SECRET",
    });
    const { createKey, fetchKeys } = useAdminServices();

    const created = await createKey("prod", "OCR", 3600);
    expect(created.key).toBe("mbk_abc123SECRET");
    expect(created.serviceName).toBe("OCR");
    expect(fetchMock.mock.calls[0][0]).toBe("/api/admin/worker-keys");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      label: "prod",
      service_name: "OCR",
      expires_in_seconds: 3600,
    });

    stubFetch({
      items: [
        {
          id: "k1",
          label: "prod",
          service_name: null,
          prefix: "mbk_abc123",
          created_at: "2026-12-03T10:00:00Z",
          last_used_at: null,
          revoked_at: null,
        },
      ],
      total: 1,
    });
    const listed = await fetchKeys();
    expect(listed.items[0]).not.toHaveProperty("key");
    expect(listed.items[0].serviceName).toBeNull();
  });

  it("sends no service name when the key is for any service", async () => {
    const fetchMock = stubFetch({
      id: "k2",
      label: "",
      service_name: null,
      prefix: "mbk_x",
      created_at: "",
      last_used_at: null,
      revoked_at: null,
      key: "mbk_xSECRET",
    });

    await useAdminServices().createKey("", "", null);

    const sent = JSON.parse(fetchMock.mock.calls[0][1].body);
    expect(sent.service_name).toBeNull();
    expect(sent.expires_in_seconds).toBeNull();
  });

  it("drops a deleted service from the list", async () => {
    stubFetch({ items: [rawService()], total: 1 });
    const { services, total, fetchServices, deleteService } = useAdminServices();
    await fetchServices();

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    await deleteService("s1");

    expect(services.value).toEqual([]);
    expect(total.value).toBe(0);
  });
});
