import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import GroupsPage from "./GroupsPage.vue";

const fetchMine = vi.fn().mockResolvedValue(undefined);

vi.mock("@/composables/useGroups", () => ({
  useGroups: () => ({
    myGroups: ref([
      { id: "1", name: "Boulangers", description: "Équipe de prod", role: "admin", rateLimit: null, groupRateLimit: 60 },
      { id: "2", name: "Clients", description: "", role: "member", rateLimit: 5, groupRateLimit: null },
    ]),
    myGroupsTotal: ref(2),
    loading: ref(false),
    fetchMine,
  }),
  PAGE_SIZE: 12,
}));

vi.mock("@/composables/useAuth", () => ({ useAuth: () => ({ isAdmin: ref(false) }) }));

const stubs = {
  RateLimitField: true,
  GroupServicesPanel: { template: "<div class='stub-services' />" },
  GroupMembersPanel: { template: "<div class='stub-panel' />" },
  ApiKeysPanel: { template: "<div class='stub-keys' />" },
  DsfrModal: {
    props: ["opened"],
    template: "<div class='stub-modal' :data-opened='opened'><slot /></div>",
  },
  DsfrBadge: true,
};

async function open(wrapper: ReturnType<typeof mount>, name: string) {
  const card = wrapper.findAll(".fr-card__title button").find((b) => b.text() === name);
  await card!.trigger("click");
}

async function tab(wrapper: ReturnType<typeof mount>, label: string) {
  await wrapper.findAll("[role=tab]").find((t) => t.text() === label)!.trigger("click");
}

describe("GroupsPage", () => {
  it("shows one card per group and no modal until one is clicked", async () => {
    const wrapper = mount(GroupsPage, { global: { stubs } });
    await flushPromises();

    expect(wrapper.findAll(".fr-card")).toHaveLength(2);
    expect(wrapper.find(".stub-modal").attributes("data-opened")).toBe("false");
  });

  it("opens member management for a group the caller administers", async () => {
    const wrapper = mount(GroupsPage, { global: { stubs } });
    await flushPromises();

    await open(wrapper, "Boulangers");

    expect(wrapper.find(".stub-modal").attributes("data-opened")).toBe("true");
    // One section at a time: the general one first, the others behind their tab.
    expect(wrapper.findAll("[role=tab]").map((t) => t.text())).toEqual([
      "Général",
      "Services",
      "Membres",
      "Clés d'API",
    ]);
    expect(wrapper.findAll(".stub-panel")).toHaveLength(0);

    await tab(wrapper, "Membres");
    expect(wrapper.findAll(".stub-panel")).toHaveLength(1);
    expect(wrapper.findAll(".stub-keys")).toHaveLength(0);

    await tab(wrapper, "Clés d'API");
    expect(wrapper.findAll(".stub-keys")).toHaveLength(1);
    expect(wrapper.findAll(".stub-panel")).toHaveLength(0);
  });

  it("does not offer member management for a group where the caller is only a member", async () => {
    const wrapper = mount(GroupsPage, { global: { stubs } });
    await flushPromises();

    await open(wrapper, "Clients");

    expect(wrapper.find(".stub-modal").attributes("data-opened")).toBe("true");
    expect(wrapper.findAll("[role=tab]").map((t) => t.text())).toEqual(["Général", "Services"]);
    expect(wrapper.findAll(".stub-panel")).toHaveLength(0);
    expect(wrapper.text()).toContain("5 requêtes par minute");
  });

  it("lets only a platform admin edit the group's limit, others just read it", async () => {
    const wrapper = mount(GroupsPage, { global: { stubs } });
    await flushPromises();

    await open(wrapper, "Boulangers");

    expect(wrapper.findComponent({ name: "RateLimitField" }).exists()).toBe(false);
    expect(wrapper.text()).toContain("60 requêtes par minute, partagées");
  });
});
