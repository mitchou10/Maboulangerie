import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import ProfilePage from "./ProfilePage.vue";

const fetchMine = vi.fn().mockResolvedValue(undefined);
const profile = ref<Record<string, unknown> | null>(null);
const isAdmin = ref(false);

vi.mock("@/composables/useAuth", () => ({
  useAuth: () => ({ profile, isAdmin }),
}));

vi.mock("@/composables/useGroups", () => ({
  useGroups: () => ({
    myGroups: ref([
      { id: "1", name: "Boulangers", role: "admin" },
      { id: "2", name: "Clients", role: "member" },
    ]),
    loading: ref(false),
    fetchMine,
  }),
}));

const stubs = {
  DsfrBadge: { props: ["label"], template: "<span class='badge'>{{ label }}</span>" },
  DsfrTag: { props: ["label"], template: "<span class='tag'>{{ label }}</span>" },
};

beforeEach(() => {
  isAdmin.value = false;
  profile.value = {
    userId: "abc-123",
    email: "jean@example.com",
    firstName: "Jean",
    lastName: "Boulanger",
    roles: ["employe"],
    realmRoles: ["mirai-staff"],
    keycloakGroups: ["/mirai/team"],
    isAdmin: false,
    emailVerified: true,
  };
});

describe("ProfilePage", () => {
  it("shows the identity, the roles and both kinds of groups of the user", async () => {
    const wrapper = mount(ProfilePage, { global: { stubs } });
    await flushPromises();
    const text = wrapper.text();

    expect(text).toContain("Jean Boulanger");
    expect(text).toContain("jean@example.com");
    expect(text).toContain("Vérifié");
    expect(text).toContain("abc-123");
    expect(text).toContain("employe");
    expect(text).toContain("mirai-staff");
    expect(text).toContain("/mirai/team");
    expect(text).toContain("Boulangers");
    expect(text).toContain("Admin du groupe");
    expect(text).toContain("Clients");
    expect(text).toContain("Membre");
    expect(fetchMine).toHaveBeenCalled();
  });

  it("shows the platform admin role, and 'Aucun' where there is nothing", async () => {
    isAdmin.value = true;
    profile.value = {
      ...profile.value,
      roles: [],
      realmRoles: [],
      keycloakGroups: [],
      emailVerified: false,
    };
    const wrapper = mount(ProfilePage, { global: { stubs } });
    await flushPromises();
    const text = wrapper.text();

    expect(text).toContain("Administrateur");
    expect(text).toContain("Non vérifié");
    expect(text.match(/Aucun/g)?.length).toBe(3);
  });
});
