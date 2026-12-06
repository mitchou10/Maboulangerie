import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ServiceInstance } from "@/composables/useAdminServices";

import ServiceInstancesPanel from "./ServiceInstancesPanel.vue";

const GB = 1024 ** 3;
const instance = (id: string, info: Record<string, unknown>, alive = true): ServiceInstance => ({
  instanceId: id,
  version: "1.0.0",
  info,
  startedAt: "2026-12-04T10:00:00Z",
  lastHeartbeatAt: new Date().toISOString(),
  alive,
});

const fetchInstances = vi.fn();
vi.mock("@/composables/useAdminServices", () => ({ useAdminServices: () => ({ fetchInstances }) }));

const stubs = {
  DsfrBadge: { props: ["label"], template: "<span class='badge'>{{ label }}</span>" },
  DsfrButton: { props: ["label"], template: "<button>{{ label }}</button>" },
  DsfrAlert: true,
};

async function mountWith(items: ServiceInstance[], total = items.length) {
  fetchInstances.mockResolvedValue({ items, total });
  const wrapper = mount(ServiceInstancesPanel, { props: { serviceId: "s1" }, global: { stubs } });
  await flushPromises();
  return wrapper;
}

describe("ServiceInstancesPanel", () => {
  beforeEach(() => fetchInstances.mockReset());

  it("shows the processor, what the container may use and the machine it runs on", async () => {
    const wrapper = await mountWith([
      instance("w-1", {
        hardware: {
          cpu_model: "Intel Xeon Gold",
          cpu_count_logical: 32,
          cpu_limit_cores: 2,
          ram_total_bytes: 64 * GB,
          ram_limit_bytes: 4 * GB,
          gpus: [{ model: "NVIDIA T4", memory_bytes: 16 * GB }],
        },
      }),
    ]);

    const text = wrapper.find(".service-instances__item").text();
    expect(text).toContain("Intel Xeon Gold");
    expect(text).toContain("2 cœurs / 4 Go, sur une machine de 32 cœurs et 64 Go");
    expect(text).toContain("GPU NVIDIA T4 (16 Go)");
  });

  it("says the hardware is not given rather than leaving it empty", async () => {
    const wrapper = await mountWith([instance("w-1", {})]);

    expect(wrapper.find(".service-instances__item").text()).toContain("Matériel : Non renseigné");
    expect(wrapper.text()).not.toContain("Capacité annoncée");
  });

  it("sums the capacity of the live workers only, and counts those that did not say", async () => {
    const wrapper = await mountWith([
      instance("w-1", { hardware: { cpu_count_logical: 4, ram_total_bytes: 8 * GB } }),
      instance("w-2", { hardware: { cpu_count_logical: 32, cpu_limit_cores: 2, ram_limit_bytes: 4 * GB } }),
      instance("w-3", {}),
      instance("w-4", { hardware: { cpu_count_logical: 64, ram_total_bytes: 128 * GB } }, false),
    ]);

    const summary = wrapper.find("p.fr-text--sm").text();
    expect(summary).toContain("3 instances vivantes");
    expect(summary).toContain("6 cœurs");
    expect(summary).toContain("12 Go de mémoire");
    expect(summary).toContain("1 sans matériel renseigné");
  });
});
