import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";

import App from "./App.vue";
import AppSidebar from "@/components/AppSidebar.vue";
import VueDsfr from "@gouvminint/vue-dsfr";

async function mountApp() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/", component: { template: "<div>Home</div>" } }],
  });
  router.push("/");
  await router.isReady();
  return mount(App, { global: { plugins: [router, VueDsfr] } });
}

describe("App", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the header without a footer", async () => {
    const wrapper = await mountApp();
    expect(wrapper.text()).toContain("Maboulangerie");
    expect(wrapper.find("footer").exists()).toBe(false);
  });

  it("does not render the sidebar for an unauthenticated visitor", async () => {
    const wrapper = await mountApp();
    expect(wrapper.findComponent(AppSidebar).exists()).toBe(false);
  });
});
