import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import WorkerKeysPanel from "./WorkerKeysPanel.vue";

const baseKey = {
  id: "k1",
  label: "prod",
  serviceName: "OCR",
  expiresAt: null as string | null,
  prefix: "mbk_abc123",
  createdAt: "2026-12-03T10:00:00Z",
  lastUsedAt: null as string | null,
  revokedAt: null as string | null,
};
const keys = ref([baseKey]);
const fetchKeys = vi.fn(async () => ({ items: keys.value, total: keys.value.length }));
const createKey = vi.fn(async (..._args: unknown[]) => ({
  ...keys.value[0],
  serviceName: "OCR",
  key: "mbk_abc123SECRETVALUE",
}));
const revokeKey = vi.fn().mockResolvedValue(undefined);

vi.mock("@/composables/useAdminServices", () => ({
  useAdminServices: () => ({ fetchKeys, createKey, revokeKey }),
}));

const stubs = {
  DsfrButton: {
    props: ["label", "disabled"],
    template: "<button :disabled='disabled'>{{ label }}</button>",
  },
  DsfrInput: { props: ["modelValue"], template: "<input />" },
  DsfrSelect: {
    props: ["modelValue", "options"],
    emits: ["update:modelValue"],
    template:
      "<select class='validity' :value='modelValue' @change='$emit(\"update:modelValue\", $event.target.value)'><option v-for='o in options' :key='o.value' :value='o.value'>{{ o.text }}</option></select>",
  },
  DsfrBadge: { props: ["label"], template: "<span>{{ label }}</span>" },
  DsfrAlert: true,
};

describe("WorkerKeysPanel", () => {
  beforeEach(() => {
    keys.value = [baseKey];
  });

  it("lists keys by prefix only, never a full key", async () => {
    const wrapper = mount(WorkerKeysPanel, { global: { stubs } });
    await flushPromises();

    expect(wrapper.text()).toContain("mbk_abc123…");
    expect(wrapper.text()).toContain("jamais utilisée");
    expect(wrapper.text()).toContain("service OCR");
    expect(wrapper.text()).not.toContain("SECRET");
  });

  it("passes the label and the optional service name when creating", async () => {
    const wrapper = mount(WorkerKeysPanel, { global: { stubs } });
    await flushPromises();
    createKey.mockClear();

    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(createKey).toHaveBeenCalledWith("", "", 3600);
  });

  it("shows a freshly created key once, with a warning, until it is hidden", async () => {
    const wrapper = mount(WorkerKeysPanel, { global: { stubs } });
    await flushPromises();

    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(createKey).toHaveBeenCalled();
    expect(wrapper.text()).toContain("mbk_abc123SECRETVALUE");
    expect(wrapper.text()).toContain("ne sera plus jamais affichée");

    // The environment of the worker is given ready to paste, with the new key in it.
    expect(wrapper.text()).toContain("MABOULANGERIE_API_KEY=mbk_abc123SECRETVALUE");
    expect(wrapper.text()).toContain("MABOULANGERIE_URL=");
    expect(wrapper.text()).toContain("MABOULANGERIE_SERVICE=OCR");

    const hide = wrapper.findAll("button").find((b) => b.text() === "Masquer")!;
    await hide.trigger("click");

    expect(wrapper.text()).not.toContain("SECRETVALUE");
  });

  it("proposes a short validity by default and lets it be changed or removed", async () => {
    const wrapper = mount(WorkerKeysPanel, { global: { stubs } });
    await flushPromises();
    expect((wrapper.find(".validity").element as HTMLSelectElement).value).toBe("3600");

    createKey.mockClear();
    await wrapper.find(".validity").setValue("604800");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    await wrapper.find(".validity").setValue("never");
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(createKey.mock.calls.map((c) => c[2])).toEqual([604800, null]);
  });

  it("says when a key expires, and marks an expired one", async () => {
    keys.value = [
      { ...baseKey, id: "soon", expiresAt: new Date(Date.now() + 40 * 60000).toISOString() },
      { ...baseKey, id: "old", expiresAt: new Date(Date.now() - 1000).toISOString() },
      { ...baseKey, id: "forever", expiresAt: null },
    ];
    const wrapper = mount(WorkerKeysPanel, { global: { stubs } });
    await flushPromises();

    expect(wrapper.text()).toMatch(/expire dans (39|40) min/);
    expect(wrapper.text()).toContain("expirée");
    expect(wrapper.text()).toContain("n'expire pas");
    expect(wrapper.text()).toContain("Expirée");
  });

  it("copies the configuration, not just the key", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    const wrapper = mount(WorkerKeysPanel, { global: { stubs } });
    await flushPromises();
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    const copy = wrapper.findAll("button").find((b) => b.text() === "Copier la configuration")!;
    await copy.trigger("click");

    expect(writeText.mock.calls[0][0]).toContain("MABOULANGERIE_API_KEY=mbk_abc123SECRETVALUE");
    expect(wrapper.text()).toContain("Configuration copiée");
    vi.unstubAllGlobals();
  });

  it("revokes a key and reloads the list", async () => {
    const wrapper = mount(WorkerKeysPanel, { global: { stubs } });
    await flushPromises();
    fetchKeys.mockClear();

    const revoke = wrapper.findAll("button").find((b) => b.text() === "Révoquer")!;
    await revoke.trigger("click");
    await flushPromises();

    expect(revokeKey).toHaveBeenCalledWith("k1");
    expect(fetchKeys).toHaveBeenCalled();
  });
});
