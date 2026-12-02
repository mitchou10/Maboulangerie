import { describe, expect, it } from "vitest";

import { exampleFromSchema, taskCurl } from "./taskExample";

describe("exampleFromSchema", () => {
  it("builds an object from its required properties, using defaults and types", () => {
    expect(
      exampleFromSchema({
        type: "object",
        required: ["s3_key", "threshold"],
        properties: {
          s3_key: { type: "string" },
          threshold: { type: "number", default: 0.5 },
          other: { type: "string" },
        },
      }),
    ).toEqual({ s3_key: "string", threshold: 0.5 });
  });

  it("handles arrays, enums and nothing", () => {
    expect(
      exampleFromSchema({ type: "array", items: { enum: ["a", "b"] } }),
    ).toEqual(["a"]);
    expect(exampleFromSchema(null)).toBeNull();
  });
});

describe("taskCurl", () => {
  it("gives a curl to run the task with a client key", () => {
    const curl = taskCurl(
      "http://x",
      "s1",
      "ocr",
      { type: "object", properties: { a: { type: "integer" } } },
      null,
    );
    expect(curl).toContain("curl -X POST 'http://x/api/services/s1/tasks/ocr'");
    expect(curl).toContain("X-API-Key: mbc_");
    expect(curl).toContain('"a": 0');
    expect(curl).toContain('"params": {}');
  });
});
