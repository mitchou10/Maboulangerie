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
          JSON.stringify([
            { id: "1", name: "Boulangers", description: "", role: "admin" },
            { id: "2", name: "Clients", description: "Nos clients", role: "member" },
          ]),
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

  it("inserts a newly created group in alphabetical order", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            id: "3",
            name: "Analystes",
            description: "",
            created_at: "2026-01-01T00:00:00Z",
          }),
          { status: 201 },
        ),
      ),
    );

    const { allGroups, createGroup } = useGroups();
    allGroups.value = [{ id: "9", name: "Zythologues", description: "", createdAt: "" }];

    await createGroup("Analystes", "");

    expect(allGroups.value.map((group) => group.name)).toEqual(["Analystes", "Zythologues"]);
  });
});
