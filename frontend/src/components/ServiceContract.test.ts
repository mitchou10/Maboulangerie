import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import type { TaskDefinition } from "@/composables/useAdminServices";

import ServiceContract from "./ServiceContract.vue";

const task = (overrides: Partial<TaskDefinition> = {}): TaskDefinition => ({
  name: "ocr",
  description: "",
  inputSchema: null,
  paramsSchema: null,
  outputSchema: null,
  ...overrides,
});

describe("ServiceContract", () => {
  it("shows each task with its input, params and output schema as JSON", () => {
    const wrapper = mount(ServiceContract, {
      props: {
        tasks: [
          task({
            description: "Lit un document",
            inputSchema: { type: "object", required: ["s3_key"] },
            paramsSchema: { type: "object" },
            outputSchema: { type: "object", properties: { pages: { type: "array" } } },
          }),
        ],
      },
    });

    expect(wrapper.text()).toContain("ocr");
    expect(wrapper.text()).toContain("Lit un document");
    for (const title of ["Entrée", "Paramètres", "Sortie"]) expect(wrapper.text()).toContain(title);
    expect(wrapper.findAll("pre").map((pre) => JSON.parse(pre.text()))).toEqual([
      { type: "object", required: ["s3_key"] },
      { type: "object" },
      { type: "object", properties: { pages: { type: "array" } } },
    ]);
  });

  it("lists several tasks, each with its own contract", () => {
    const wrapper = mount(ServiceContract, {
      props: {
        tasks: [task({ inputSchema: { type: "string" } }), task({ name: "classify" })],
      },
    });

    expect(wrapper.findAll("code").map((c) => c.text())).toEqual(["ocr", "classify"]);
    expect(wrapper.findAll("pre")).toHaveLength(1);
  });

  it("says when a side is not declared", () => {
    const wrapper = mount(ServiceContract, {
      props: { tasks: [task({ inputSchema: { type: "string" } })] },
    });

    expect(wrapper.text()).toContain("Sortie — non déclarée");
  });

  it("says so when no task is declared", () => {
    const wrapper = mount(ServiceContract, { props: { tasks: [] } });

    expect(wrapper.find("pre").exists()).toBe(false);
    expect(wrapper.text()).toContain("Aucune tâche déclarée");
  });
});
