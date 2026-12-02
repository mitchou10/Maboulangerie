import { afterEach, describe, expect, it, vi } from "vitest";

import { useGroups } from "./useGroups";

describe("useGroups", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("maps each entry's role when fetching the groups the caller belongs to", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            items: [
              { id: "1", name: "Boulangers", description: "", role: "admin" },
              { id: "2", name: "Clients", description: "Nos clients", role: "member" },
            ],
            total: 2,
            limit: 20,
            offset: 0,
          }),
          { status: 200 },
        ),
      ),
    );

    const { myGroups, fetchMine } = useGroups();
    await fetchMine();

    expect(myGroups.value).toEqual([
      { id: "1", name: "Boulangers", description: "", role: "admin" },
      { id: "2", name: "Clients", description: "Nos clients", role: "member" },
    ]);
  });

  it("asks the backend for the requested page and keeps the total", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ items: [], total: 45, limit: 20, offset: 40 }), {
          status: 200,
        }),
      );
    vi.stubGlobal("fetch", fetchMock);

    const { allGroupsTotal, fetchAll } = useGroups();
    await fetchAll(2);

    expect(fetchMock.mock.calls[0][0]).toBe("/api/groups?limit=12&offset=24");
    expect(allGroupsTotal.value).toBe(45);
  });

  it("patches the group's limit and reflects it in both lists", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);

    const { allGroups, myGroups, setGroupRateLimit } = useGroups();
    allGroups.value = [{ id: "g", name: "A", description: "", rateLimit: null, createdAt: "" }];
    myGroups.value = [
      {
        id: "g",
        name: "A",
        description: "",
        role: "member",
        rateLimit: null,
        groupRateLimit: null,
      },
    ];

    await setGroupRateLimit("g", 60);

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/groups/g/rate-limit");
    expect(init.method).toBe("PATCH");
    expect(JSON.parse(init.body)).toEqual({ rate_limit: 60 });
    expect(allGroups.value[0].rateLimit).toBe(60);
    expect(myGroups.value[0].groupRateLimit).toBe(60);
  });

  it("links and unlinks a service with PUT and DELETE on the group", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const { grantService, revokeService } = useGroups();
    await grantService("g", "s");
    await revokeService("g", "s");

    expect(fetchMock.mock.calls.map(([url, init]) => [url, init.method])).toEqual([
      ["/api/groups/g/services/s", "PUT"],
      ["/api/groups/g/services/s", "DELETE"],
    ]);
  });
});
