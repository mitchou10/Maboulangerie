import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import ServicesPage from "./ServicesPage.vue";

const isAdmin = ref(false);
const fetchMine = vi.fn().mockResolvedValue(undefined);
const myServices = ref([
  {
    id: "1",
    name: "OCR",
    description: "Extraction de texte.",
    type: "simple",
    status: "healthy",
    tasks: [],
    groups: ["Boulangers", "Clients"],
  },
]);

vi.mock("@/composables/useAuth", () => ({ useAuth: () => ({ isAdmin }) }));
vi.mock("@/composables/useMyServices", () => ({
  useMyServices: () => ({
    myServices,
    total: ref(1),
    loading: ref(false),
    fetchMine,
  }),
}));

const stubs = {
  ServicesManager: { template: "<div class='stub-manager' />" },
  ServiceStatusBadge: { props: ["status"], template: "<span class='status'>{{ status }}</span>" },
};

describe("ServicesPage", () => {
  beforeEach(() => fetchMine.mockClear());

  it("gives the platform admin the management view", async () => {
    isAdmin.value = true;
    const wrapper = mount(ServicesPage, { global: { stubs } });
    await flushPromises();

    expect(wrapper.find(".stub-manager").exists()).toBe(true);
    expect(fetchMine).not.toHaveBeenCalled();
  });

  it("shows everyone else the services their groups give access to, and through which", async () => {
    isAdmin.value = false;
    const wrapper = mount(ServicesPage, { global: { stubs } });
    await flushPromises();

    expect(wrapper.find(".stub-manager").exists()).toBe(false);
    expect(fetchMine).toHaveBeenCalledWith(0);
    expect(wrapper.text()).toContain("OCR");
    expect(wrapper.find(".status").text()).toBe("healthy");
    expect(wrapper.text()).toContain("Via Boulangers, Clients");
    expect(wrapper.text()).toContain("Type : Simple (broker)");
  });

  it("explains that access comes from groups when there is none", async () => {
    isAdmin.value = false;
    myServices.value = [];
    const wrapper = mount(ServicesPage, { global: { stubs } });
    await flushPromises();

    expect(wrapper.text()).toContain("passe par vos groupes");
  });
});
