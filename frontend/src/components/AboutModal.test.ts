import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import AboutModal from "./AboutModal.vue";

const DsfrModal = {
  props: ["opened", "title"],
  template: "<div class='modal'><h2>{{ title }}</h2><slot /></div>",
};

function mountModal(opened = false) {
  return mount(AboutModal, { props: { opened }, global: { stubs: { DsfrModal } } });
}

describe("AboutModal", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("reads the backend status when it opens, and shows both versions", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ status: "ok", version: "9.9.9" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    const wrapper = mountModal(false);
    expect(fetchMock).not.toHaveBeenCalled();

    await wrapper.setProps({ opened: true });
    await flushPromises();

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(wrapper.text()).toContain("v9.9.9");
    expect(wrapper.text()).toContain("Opérationnel");
    expect(wrapper.text()).toContain("Maboulangerie v");
  });

  it("reports an unavailable backend", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("down")));

    const wrapper = mountModal(false);
    await wrapper.setProps({ opened: true });
    await flushPromises();

    expect(wrapper.text()).toContain("Indisponible");
    expect(wrapper.text()).toContain("v?");
  });
});
