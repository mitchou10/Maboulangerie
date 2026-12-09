import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import TutorialsPage from "./TutorialsPage.vue";

describe("TutorialsPage", () => {
  it("has a summary linking to each of its sections", () => {
    const wrapper = mount(TutorialsPage);

    const links = wrapper.findAll(".fr-summary__link");
    expect(links.map((link) => link.attributes("href"))).toEqual([
      "#principe",
      "#worker-sdk",
      "#worker-http",
      "#utiliser-taches",
    ]);
    for (const link of links) {
      const id = link.attributes("href")!.slice(1);
      expect(wrapper.find(`section#${id}`).exists()).toBe(true);
    }
  });

  it("explains both ways of adding a worker and how to run a task", () => {
    const text = mount(TutorialsPage).text();

    expect(text).toContain("Ajouter un worker avec le SDK");
    expect(text).toContain("Ajouter un worker sans le SDK");
    expect(text).toContain("Utiliser les tâches");
    // The endpoints of the protocol, so a worker can be written without the SDK.
    expect(text).toContain("/api/registry/register");
    expect(text).toContain("/api/registry/heartbeat");
    expect(text).toContain("/api/registry/tasks/$TASK/$1");
    for (const step of ["start", "progress", "logs", "complete", "fail"]) {
      expect(text).toContain(`call ${step} `);
    }
    expect(text).toContain("/api/services/$SERVICE_ID/tasks/ocr");
    expect(text).toContain("maboulangerie.run");
  });
});
