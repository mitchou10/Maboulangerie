import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import ServicesManager from "./ServicesManager.vue";

const fetchServices = vi.fn().mockResolvedValue(undefined);

vi.mock("@/composables/useAdminServices", () => ({
  useAdminServices: () => ({
    services: ref([
      {
        id: "1",
        name: "OCR",
        description: "texte",
        tasks: [],
        aliveInstances: 2,
        silentInstances: 0,
        status: "healthy",
        registeredAt: null,
        lastSeenAt: null,
        createdAt: "",
      },
    ]),
    total: ref(1),
    loading: ref(false),
    fetchServices,
  }),
}));

const stubs = {
  ServiceStatusBadge: true,
  DsfrModal: {
    props: ["opened", "title"],
    template: "<div class='stub-modal' :data-opened='opened'><slot /></div>",
  },
  ServiceInstancesPanel: { template: "<div class='stub-instances' />" },
  ServiceTasksPanel: { template: "<div class='stub-tasks' />" },
  ServiceGroupsPanel: { template: "<div class='stub-groups' />" },
  WorkerKeysPanel: { template: "<div class='stub-keys' />" },
  RouterLink: { template: "<a><slot /></a>" },
  DsfrInput: true,
  DsfrButton: {
    props: ["label"],
    template: "<button>{{ label }}</button>",
  },
};

describe("ServicesManager", () => {
  it("offers no way to create a service from the UI", async () => {
    const wrapper = mount(ServicesManager, { global: { stubs } });
    await flushPromises();

    expect(wrapper.find("form").exists()).toBe(false);
    expect(wrapper.text()).not.toContain("Enregistrer un service");
  });

  it("lists the services as cards and loads the first page", async () => {
    const wrapper = mount(ServicesManager, { global: { stubs } });
    await flushPromises();

    expect(fetchServices).toHaveBeenCalledWith(0);
    expect(wrapper.findAll(".fr-card")).toHaveLength(1);
    expect(wrapper.find(".stub-modal").attributes("data-opened")).toBe("false");
  });

  it("opens the service's modal with its instances and groups on click", async () => {
    const wrapper = mount(ServicesManager, { global: { stubs } });
    await flushPromises();

    await wrapper.find(".fr-card__title button").trigger("click");

    expect(wrapper.find(".stub-modal").attributes("data-opened")).toBe("true");
    expect(wrapper.find(".stub-instances").exists()).toBe(true);
    expect(wrapper.text()).toContain("2 instances vivantes");
    // One section at a time: the groups are behind their tab.
    expect(wrapper.find(".stub-groups").exists()).toBe(false);
    await wrapper.findAll("[role=tab]").find((t) => t.text() === "Groupes")!.trigger("click");
    expect(wrapper.find(".stub-groups").exists()).toBe(true);
    // The instance count is not something to set: there is no field for it.
    expect(wrapper.text()).not.toContain("voulue");
  });

  it("links to the worker keys tab instead of managing keys itself", async () => {
    const wrapper = mount(ServicesManager, { global: { stubs } });
    await flushPromises();

    const link = wrapper.find("a, router-link-stub");
    expect(link.text()).toContain("Gérer les clés de worker");
    expect(wrapper.find(".stub-keys").exists()).toBe(false);
  });
});
