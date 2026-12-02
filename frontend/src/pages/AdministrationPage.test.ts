import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";

import AdministrationPage from "./AdministrationPage.vue";

async function mountAdministrationPage() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      {
        path: "/administration",
        component: AdministrationPage,
        children: [
          { path: "groupes", name: "administration-groups", component: { template: "<div>Groupes</div>" } },
          { path: "services", name: "administration-services", component: { template: "<div>Services</div>" } },
          { path: "cles", name: "administration-keys", component: { template: "<div>Clés</div>" } },
        ],
      },
    ],
  });
  router.push("/administration/groupes");
  await router.isReady();
  return mount(AdministrationPage, { global: { plugins: [router] } });
}

describe("AdministrationPage", () => {
  it("marks the tab matching the current nested route as selected", async () => {
    const wrapper = await mountAdministrationPage();

    const tab = wrapper.get('[role="tab"]');
    expect(tab.attributes("aria-selected")).toBe("true");
    expect(wrapper.text()).toContain("Groupes");
  });

  it("offers Services and worker keys tabs next to Groupes", async () => {
    const wrapper = await mountAdministrationPage();

    const labels = wrapper.findAll('[role="tab"]').map((tab) => tab.text());
    // The page is mounted directly and its own route renders it once more in the RouterView: only
    // the outer set of tabs matters here.
    expect(labels.slice(0, 3)).toEqual(["Groupes", "Services", "Clés de worker"]);
  });
});
