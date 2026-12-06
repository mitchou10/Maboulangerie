import { describe, expect, it } from "vitest";

import { formatBytes, formatEmissions, formatEnergy, formatPercent, share } from "./units";

// Intl met une espace fine insécable dans les milliers : on compare avec des espaces simples.
const plain = (text: string) => text.replace(/\s/g, " ");

describe("formatEnergy", () => {
  it.each([
    [2.5e-7, "250 µWh"],
    [2.5e-6, "2,5 mWh"],
    [0.0034, "3,4 Wh"],
    [1.234, "1,23 kWh"],
    [1500, "1 500 kWh"],
    [0, "0 Wh"],
    [null, "—"],
    [undefined, "—"],
    [Number.NaN, "—"],
  ])("%s kWh → %s", (value, expected) => {
    expect(plain(formatEnergy(value as number | null))).toBe(expected);
  });
});

describe("formatEmissions", () => {
  it.each([
    [1.2e-5, "12 mgCO₂e"],
    [0.0034, "3,4 gCO₂e"],
    [1.2, "1,2 kgCO₂e"],
    [3e-10, "0,3 µgCO₂e"],
    [0, "0 gCO₂e"],
    [null, "—"],
  ])("%s kg → %s", (value, expected) => {
    expect(formatEmissions(value as number | null)).toBe(expected);
  });
});

describe("formatBytes", () => {
  it.each([
    [512 * 1024 ** 2, "512 Mo"],
    [1.5 * 1024 ** 3, "1,5 Go"],
    [900, "900 o"],
    [0, "0 o"],
    [null, "—"],
  ])("%s → %s", (value, expected) => {
    expect(formatBytes(value as number | null)).toBe(expected);
  });
});

it("formats a percentage and a share", () => {
  expect(formatPercent(42.4)).toBe("42 %");
  expect(formatPercent(null)).toBe("—");
  expect(share(1, 4)).toBe(25);
  expect(share(1, 0)).toBe(0);
  expect(share(9, 3)).toBe(100);
});
