import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

import type { AdminService } from "@/composables/useAdminServices";
import type { Task } from "@/composables/useTasks";

import ServiceModal from "./ServiceModal.vue";

vi.mock("@/composables/useAdminServices", () => ({
  useAdminServices: () => ({ refreshService: vi.fn(), deleteService: vi.fn() }),
}));

const service: AdminService = {
  id: "s1",
  name: "OCR",
  description: "",
  queue: "celery",
  type: "simple",
  tasks: [
    {
      name: "ocr",
      description: "",
      inputSchema: { type: "object" },
      paramsSchema: null,
      outputSchema: null,
    },
  ],
  aliveInstances: 1,
  silentInstances: 0,
  status: "healthy",
  registeredAt: null,
  lastSeenAt: null,
  createdAt: "",
};

const run: Task = {
  id: "t1",
  serviceId: "s1",
  serviceName: "OCR",
  taskName: "ocr",
  status: "succeeded",
  progress: 100,
  progressMessage: null,
  error: null,
  createdAt: "2026-12-04T10:00:00Z",
  startedAt: null,
  finishedAt: null,
  energyKwh: null,
  emissionsKg: null,
  emissionsEstimated: null,
  waitSeconds: null,
  runSeconds: null,
};

const stubs = {
  DsfrModal: { props: ["opened"], template: "<div class='modal'><slot /></div>" },
  ServiceStatusBadge: true,
  ServiceInstancesPanel: { template: "<div class='stub-instances' />" },
  ServiceGroupsPanel: { template: "<div class='stub-groups' />" },
  ServiceContract: { props: ["tasks"], template: "<div class='stub-contract'>{{ tasks.length }}</div>" },
  ServiceTasksPanel: {
    props: ["serviceId", "taskNames"],
    emits: ["select"],
    template: "<button class='stub-runs' @click=\"$emit('select', $attrs.run)\">{{ taskNames.join(',') }}</button>",
  },
  TaskDetail: { props: ["task"], template: "<div class='stub-detail'>{{ task.id }}</div>" },
  DsfrButton: {
    props: ["label"],
    template: "<button class='btn'>{{ label }}</button>",
  },
};

const tab = (wrapper: ReturnType<typeof mount>, label: string) =>
  wrapper.findAll("[role=tab]").find((t) => t.text() === label)!;

describe("ServiceModal", () => {
  it("splits the service into General, Tâches and Groupes", async () => {
    const wrapper = mount(ServiceModal, { props: { service }, global: { stubs } });
    await flushPromises();

    expect(wrapper.findAll("[role=tab]").map((t) => t.text())).toEqual([
      "Général",
      "Tâches",
      "Groupes",
    ]);
    expect(wrapper.find(".stub-instances").exists()).toBe(true);
    expect(wrapper.find(".stub-runs").exists()).toBe(false);
    expect(wrapper.find(".stub-groups").exists()).toBe(false);
    expect(wrapper.text()).toContain("Type : Simple (broker)");
  });

  it("shows the runs of the service, then the declared tasks and their contract", async () => {
    const wrapper = mount(ServiceModal, { props: { service }, global: { stubs } });
    await tab(wrapper, "Tâches").trigger("click");

    expect(wrapper.find(".stub-runs").text()).toBe("ocr");
    expect(wrapper.find(".stub-contract").text()).toBe("1");
    expect(wrapper.find(".stub-instances").exists()).toBe(false);
  });

  it("opens a run's detail and logs in place, with a way back", async () => {
    const wrapper = mount(ServiceModal, {
      props: { service },
      attrs: {},
      global: { stubs: { ...stubs, ServiceTasksPanel: {
        props: ["serviceId", "taskNames"],
        emits: ["select"],
        template: "<button class='stub-runs' @click=\"$emit('select', run)\">runs</button>",
        data: () => ({ run }),
      } } },
    });
    await tab(wrapper, "Tâches").trigger("click");

    await wrapper.find(".stub-runs").trigger("click");
    expect(wrapper.find(".stub-detail").text()).toBe("t1");
    expect(wrapper.find(".stub-runs").exists()).toBe(false);

    await wrapper.findAll(".btn").find((b) => b.text().includes("Retour"))!.trigger("click");
    expect(wrapper.find(".stub-detail").exists()).toBe(false);
    expect(wrapper.find(".stub-runs").exists()).toBe(true);
  });

  it("starts on General again for another service", async () => {
    const wrapper = mount(ServiceModal, { props: { service }, global: { stubs } });
    await tab(wrapper, "Groupes").trigger("click");
    expect(wrapper.find(".stub-groups").exists()).toBe(true);

    await wrapper.setProps({ service: { ...service, id: "s2", name: "Mail" } });

    expect(wrapper.find(".stub-groups").exists()).toBe(false);
    expect(wrapper.find(".stub-instances").exists()).toBe(true);
  });
});
