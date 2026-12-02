import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

import CreateGroupForm from "./CreateGroupForm.vue";
import VueDsfr from "@gouvminint/vue-dsfr";

const createGroup = vi.fn();

vi.mock("@/composables/useGroups", () => ({
  useGroups: () => ({ createGroup }),
}));

function mountForm() {
  return mount(CreateGroupForm, { global: { plugins: [VueDsfr] } });
}

describe("CreateGroupForm", () => {
  it("creates the group and emits 'created' on success", async () => {
    createGroup.mockResolvedValue({ id: "1", name: "Analystes", description: "", createdAt: "" });
    const wrapper = mountForm();

    await wrapper.find("input").setValue("Analystes");
    await wrapper.find("form").trigger("submit.prevent");
    await flushPromises();

    expect(createGroup).toHaveBeenCalledWith("Analystes", "");
    expect(wrapper.emitted("created")).toHaveLength(1);
  });

  it("shows an error and does not emit 'created' when creation fails", async () => {
    createGroup.mockRejectedValue(new Error("boom"));
    const wrapper = mountForm();

    await wrapper.find("input").setValue("Analystes");
    await wrapper.find("form").trigger("submit.prevent");
    await flushPromises();

    expect(wrapper.emitted("created")).toBeUndefined();
    expect(wrapper.text()).toContain("Le groupe n'a pas pu être créé.");
  });
});
