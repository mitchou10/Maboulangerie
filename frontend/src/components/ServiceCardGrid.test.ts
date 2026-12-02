import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import type { AdminService } from "@/composables/useAdminServices";

import ServiceCardGrid from "./ServiceCardGrid.vue";

const service = (overrides: Partial<AdminService>): AdminService => ({
  id: "1",
  name: "OCR",
  description: "",
  queue: "ocr",
  inputSchema: null,
  outputSchema: null,
  aliveInstances: 2,
  silentInstances: 1,
  status: "degraded",
  registeredAt: null,
  lastSeenAt: null,
  createdAt: "",
  ...overrides,
});

const stubs = { DsfrBadge: { props: ["label"], template: "<span class='badge'>{{ label }}</span>" } };

describe("ServiceCardGrid", () => {
  it("shows the status, the alive instances and how many went silent", () => {
    const wrapper = mount(ServiceCardGrid, {
      props: { services: [service({})] },
      global: { stubs },
    });

    expect(wrapper.find(".badge").text()).toBe("Dégradé");
    expect(wrapper.text()).toContain("2 instances vivantes");
    expect(wrapper.text()).toContain("1 muette");
  });

  it("shows the queue of the service, when a worker has declared one", () => {
    const wrapper = mount(ServiceCardGrid, {
      props: { services: [service({}), service({ id: "2", name: "Mail", queue: null })] },
      global: { stubs },
    });

    expect(wrapper.text()).toContain("Queue ocr");
    expect(wrapper.text().match(/Queue/g)).toHaveLength(1);
  });

  it("says nothing about silent instances when none is silent", () => {
    const wrapper = mount(ServiceCardGrid, {
      props: { services: [service({ aliveInstances: 1, silentInstances: 0, status: "healthy" })] },
      global: { stubs },
    });

    expect(wrapper.text()).toContain("1 instance vivante");
    expect(wrapper.text()).not.toContain("muette");
  });

  it("emits the service that is clicked", async () => {
    const wrapper = mount(ServiceCardGrid, {
      props: { services: [service({ id: "a" }), service({ id: "b", name: "Mail" })] },
      global: { stubs },
    });

    await wrapper.findAll(".fr-card__title button")[1].trigger("click");

    expect(wrapper.emitted("select")![0][0]).toMatchObject({ id: "b" });
  });
});
