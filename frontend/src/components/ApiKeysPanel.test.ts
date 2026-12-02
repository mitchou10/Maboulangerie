import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import ApiKeysPanel from "./ApiKeysPanel.vue";

const baseKey = {
  id: "k1",
  label: "facturation",
  prefix: "mbc_abc123",
  createdAt: "2026-12-04T10:00:00Z",
  expiresAt: null as string | null,
  lastUsedAt: null as string | null,
  revokedAt: null as string | null,
};
const keys = ref([baseKey]);
const fetchKeys = vi.fn(async () => ({ items: keys.value, total: keys.value.length }));
const createKey = vi.fn(async (..._args: unknown[]) => ({ ...baseKey, key: "mbc_abc123SECRET" }));
const revokeKey = vi.fn().mockResolvedValue(undefined);
const useApiKeys = vi.fn((_groupId?: string) => ({ fetchKeys, createKey, revokeKey }));

vi.mock("@/composables/useApiKeys", () => ({
  useApiKeys: (groupId?: string) => useApiKeys(groupId),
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

describe("ApiKeysPanel", () => {
  beforeEach(() => {
    keys.value = [baseKey];
    useApiKeys.mockClear();
    createKey.mockClear();
  });

  it("manages the keys of the signed-in person by default", async () => {
    const wrapper = mount(ApiKeysPanel, { global: { stubs } });
    await flushPromises();

    expect(useApiKeys).toHaveBeenCalledWith(undefined);
    expect(wrapper.text()).toContain("Mes clés d'API");
    expect(wrapper.text()).toContain("mbc_abc123…");
    expect(wrapper.text()).not.toContain("SECRET");
  });

  it("manages the service account of a group when given one", async () => {
    const wrapper = mount(ApiKeysPanel, { props: { groupId: "g1" }, global: { stubs } });
    await flushPromises();

    expect(useApiKeys).toHaveBeenCalledWith("g1");
    expect(wrapper.text()).toContain("Clés du compte de service");
  });

  it("proposes 30 days by default, and lets it be changed or removed", async () => {
    const wrapper = mount(ApiKeysPanel, { global: { stubs } });
    await flushPromises();
    expect((wrapper.find(".validity").element as HTMLSelectElement).value).toBe("2592000");

    await wrapper.find("form").trigger("submit");
    await flushPromises();
    await wrapper.find(".validity").setValue("never");
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(createKey.mock.calls.map((c) => c[1])).toEqual([2592000, null]);
  });

  it("shows a created key once, until it is hidden", async () => {
    const wrapper = mount(ApiKeysPanel, { global: { stubs } });
    await flushPromises();
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(wrapper.text()).toContain("mbc_abc123SECRET");
    expect(wrapper.text()).toContain("ne sera plus jamais affichée");

    await wrapper.findAll("button").find((b) => b.text() === "Masquer")!.trigger("click");
    expect(wrapper.text()).not.toContain("SECRET");
  });

  it("marks revoked and expired keys, and can only revoke a live one", async () => {
    keys.value = [
      { ...baseKey, id: "old", expiresAt: new Date(Date.now() - 1000).toISOString() },
      { ...baseKey, id: "gone", revokedAt: "2026-12-04T11:00:00Z" },
    ];
    const wrapper = mount(ApiKeysPanel, { global: { stubs } });
    await flushPromises();

    expect(wrapper.text()).toContain("Expirée");
    expect(wrapper.text()).toContain("Révoquée");
    expect(wrapper.findAll("button").filter((b) => b.text() === "Révoquer")).toHaveLength(1);
  });

  it("revokes a key and reloads the list", async () => {
    const wrapper = mount(ApiKeysPanel, { global: { stubs } });
    await flushPromises();
    fetchKeys.mockClear();

    await wrapper.findAll("button").find((b) => b.text() === "Révoquer")!.trigger("click");
    await flushPromises();

    expect(revokeKey).toHaveBeenCalledWith("k1");
    expect(fetchKeys).toHaveBeenCalled();
  });
});
