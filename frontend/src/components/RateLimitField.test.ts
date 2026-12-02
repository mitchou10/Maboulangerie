import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import RateLimitField from "./RateLimitField.vue";

const stubs = {
  DsfrInput: {
    props: ["modelValue"],
    emits: ["update:modelValue"],
    template:
      "<input class='field' :value='modelValue' @input='$emit(\"update:modelValue\", $event.target.value)' />",
  },
  DsfrButton: {
    props: ["disabled"],
    template: "<button type='submit' :disabled='disabled'>ok</button>",
  },
};

function mountField(value: number | null) {
  return mount(RateLimitField, { props: { label: "Limite", value }, global: { stubs } });
}

describe("RateLimitField", () => {
  it("emits the number when saved", async () => {
    const wrapper = mountField(null);
    await wrapper.find(".field").setValue("30");
    await wrapper.find("form").trigger("submit");

    expect(wrapper.emitted("save")).toEqual([[30]]);
  });

  it("treats an empty field as unlimited (null)", async () => {
    const wrapper = mountField(30);
    await wrapper.find(".field").setValue("");
    await wrapper.find("form").trigger("submit");

    expect(wrapper.emitted("save")).toEqual([[null]]);
  });

  it("refuses 0, negatives and text, and shows why", async () => {
    const wrapper = mountField(null);
    for (const bad of ["0", "-3", "abc", "1.5"]) {
      await wrapper.find(".field").setValue(bad);
      await wrapper.find("form").trigger("submit");
    }

    expect(wrapper.emitted("save")).toBeUndefined();
    expect(wrapper.text()).toContain("entier supérieur ou égal à 1");
  });

  it("does not emit when nothing changed", async () => {
    const wrapper = mountField(10);
    await wrapper.find("form").trigger("submit");

    expect(wrapper.emitted("save")).toBeUndefined();
  });
});
