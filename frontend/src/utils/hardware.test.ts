import { describe, expect, it } from "vitest";

import { describeCapacity, readHardware, totalCapacity } from "./hardware";

const GB = 1024 ** 3;
const info = (hardware: unknown) => ({ hardware });

describe("readHardware", () => {
  it("reads what a worker announces", () => {
    const h = readHardware(
      info({
        cpu_model: "Xeon Gold",
        cpu_count_logical: 32,
        cpu_limit_cores: 2,
        ram_total_bytes: 64 * GB,
        ram_limit_bytes: 4 * GB,
        gpus: [{ model: "A100", memory_bytes: 40 * GB }],
      }),
    );

    expect(h).toMatchObject({ cpuModel: "Xeon Gold", limitCores: 2, ramLimitBytes: 4 * GB });
    expect(h?.gpus).toEqual([{ model: "A100", memoryBytes: 40 * GB }]);
  });

  it.each([undefined, null, {}, { hardware: null }, { hardware: "x" }, { hardware: {} }])(
    "has no hardware for %j",
    (value) => {
      expect(readHardware(value as Record<string, unknown> | null)).toBeNull();
    },
  );

  it("ignores what has the wrong type instead of showing it", () => {
    const h = readHardware(
      info({ cpu_model: 12, cpu_count_logical: "8", ram_total_bytes: -1, gpus: [null, { model: "" }, 3] }),
    );

    expect(h).toBeNull();
  });
});

describe("describeCapacity", () => {
  it("says what the container may use, and the machine it runs on", () => {
    const h = readHardware(
      info({ cpu_count_logical: 32, cpu_limit_cores: 2, ram_total_bytes: 64 * GB, ram_limit_bytes: 4 * GB }),
    )!;

    expect(describeCapacity(h)).toBe("2 cœurs / 4 Go, sur une machine de 32 cœurs et 64 Go");
  });

  it("is just the machine when nothing limits it", () => {
    const h = readHardware(info({ cpu_count_logical: 8, ram_total_bytes: 16 * GB }))!;

    expect(describeCapacity(h)).toBe("8 cœurs / 16 Go");
  });
});

describe("totalCapacity", () => {
  it("adds the limits, else the machine, and counts the unknown", () => {
    const total = totalCapacity([
      info({ cpu_count_logical: 32, cpu_limit_cores: 2, ram_limit_bytes: 4 * GB, gpus: [{ model: "T4" }] }),
      info({ cpu_count_logical: 8, ram_total_bytes: 16 * GB }),
      {},
    ]);

    expect(total).toEqual({ cores: 10, ramBytes: 20 * GB, gpus: 1, unknown: 1 });
  });
});
