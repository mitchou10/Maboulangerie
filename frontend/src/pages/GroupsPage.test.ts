import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import GroupsPage from "./GroupsPage.vue";

const fetchMine = vi.fn().mockResolvedValue(undefined);

vi.mock("@/composables/useGroups", () => ({
  useGroups: () => ({
    myGroups: ref([
      { id: "1", name: "Boulangers", description: "Équipe de prod", role: "admin" },
      { id: "2", name: "Clients", description: "", role: "member" },
    ]),
    loading: ref(false),
    fetchMine,
  }),
}));

describe("GroupsPage", () => {
  it("only shows member management for groups where the caller is a group admin", async () => {
    const wrapper = mount(GroupsPage, {
      global: { stubs: { GroupMembersPanel: { template: "<div class='stub-panel' />" } } },
    });
    await flushPromises();

    const panels = wrapper.findAll(".stub-panel");
    expect(panels).toHaveLength(1);
    expect(wrapper.text()).toContain("Boulangers");
    expect(wrapper.text()).toContain("Clients");
  });
});
