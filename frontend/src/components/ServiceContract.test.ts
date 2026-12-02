import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import ServiceContract from "./ServiceContract.vue";

describe("ServiceContract", () => {
  it("shows the input and the output schema as JSON", () => {
    const wrapper = mount(ServiceContract, {
      props: {
        inputSchema: { type: "object", required: ["url"] },
        outputSchema: { type: "object", properties: { text: { type: "string" } } },
      },
    });

    expect(wrapper.text()).toContain("Entrée");
    expect(wrapper.text()).toContain("Sortie");
    const schemas = wrapper.findAll("pre").map((pre) => JSON.parse(pre.text()));
    expect(schemas).toEqual([
      { type: "object", required: ["url"] },
      { type: "object", properties: { text: { type: "string" } } },
    ]);
  });

  it("says when a side is not declared", () => {
    const wrapper = mount(ServiceContract, {
      props: { inputSchema: { type: "string" }, outputSchema: null },
    });

    expect(wrapper.findAll("pre")).toHaveLength(1);
    expect(wrapper.text()).toContain("Sortie — non déclarée");
  });

  it("says so when nothing is declared", () => {
    const wrapper = mount(ServiceContract, { props: { inputSchema: null, outputSchema: null } });

    expect(wrapper.find("pre").exists()).toBe(false);
    expect(wrapper.text()).toContain("Aucun schéma déclaré");
  });
});
