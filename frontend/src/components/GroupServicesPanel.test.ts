import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

import GroupServicesPanel from "./GroupServicesPanel.vue";

const fetchGroupServices = vi.fn();
const grantService = vi.fn().mockResolvedValue(undefined);
const revokeService = vi.fn().mockResolvedValue(undefined);
const listAllServices = vi.fn();

vi.mock("@/composables/useGroups", () => ({
  PAGE_SIZE: 12,
  useGroups: () => ({ fetchGroupServices, grantService, revokeService }),
}));
vi.mock("@/composables/useAdminServices", () => ({
  useAdminServices: () => ({ listAllServices }),
}));

const stubs = {
  ServiceStatusBadge: { props: ["status"], template: "<span class='status'>{{ status }}</span>" },
  DsfrButton: {
    props: ["label", "disabled"],
    template: "<button :disabled='disabled'>{{ label }}</button>",
  },
  DsfrSelect: {
    props: ["modelValue", "options"],
    emits: ["update:modelValue"],
    template:
      "<select class='picker' :value='modelValue' @change='$emit(\"update:modelValue\", $event.target.value)'><option v-for='o in options' :key='o.value' :value='o.value'>{{ o.text }}</option></select>",
  },
  DsfrAlert: true,
};

beforeEach(() => {
  grantService.mockClear();
  revokeService.mockClear();
  fetchGroupServices.mockResolvedValue({
    items: [{ id: "s1", name: "OCR", description: "", status: "healthy" }],
    total: 1,
  });
  listAllServices.mockResolvedValue([
    { id: "s1", name: "OCR" },
    { id: "s2", name: "Mail" },
  ]);
});

describe("GroupServicesPanel", () => {
  it("lets a member read the services without any way to change them", async () => {
    const wrapper = mount(GroupServicesPanel, {
      props: { groupId: "g1", canEdit: false },
      global: { stubs },
    });
    await flushPromises();

    expect(wrapper.text()).toContain("OCR");
    expect(wrapper.find(".status").text()).toBe("healthy");
    expect(wrapper.find("form").exists()).toBe(false);
    expect(wrapper.text()).not.toContain("Retirer OCR");
    expect(listAllServices).not.toHaveBeenCalled();
  });

  it("lets a platform admin link a service, then reloads the list", async () => {
    const wrapper = mount(GroupServicesPanel, {
      props: { groupId: "g1", canEdit: true },
      global: { stubs },
    });
    await flushPromises();
    fetchGroupServices.mockClear();

    await wrapper.find(".picker").setValue("s2");
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(grantService).toHaveBeenCalledWith("g1", "s2");
    expect(fetchGroupServices).toHaveBeenCalled();
  });

  it("lets a platform admin remove a service", async () => {
    const wrapper = mount(GroupServicesPanel, {
      props: { groupId: "g1", canEdit: true },
      global: { stubs },
    });
    await flushPromises();

    const remove = wrapper.findAll("button").find((b) => b.text() === "Retirer OCR")!;
    await remove.trigger("click");
    await flushPromises();

    expect(revokeService).toHaveBeenCalledWith("g1", "s1");
  });
});
