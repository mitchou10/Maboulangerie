import { describe, expect, it } from "vitest";

import { formatDuration, formatRange, formatRough } from "./duration";

describe("formatDuration", () => {
  it.each([
    [0, "0 ms"],
    [0.0004, "0 ms"],
    [0.85, "850 ms"],
    [4.2, "4,2 s"],
    [59.7, "1 min 00 s"],
    [185, "3 min 05 s"],
    [3600, "1 h 00 min"],
    [7440, "2 h 04 min"],
    [null, "—"],
    [undefined, "—"],
    [-1, "—"],
    [Number.NaN, "—"],
  ])("%s s → %s", (value, expected) => {
    expect(formatDuration(value as number | null)).toBe(expected);
  });
});

describe("formatRough", () => {
  it.each([
    [0.2, "moins d'une seconde"],
    [20, "20 s"],
    [60, "1 min"],
    [95, "1 min 35 s"],
    [660, "11 min"],
    [3600, "1 h"],
    [7500, "2 h 05 min"],
  ])("%s s → %s", (value, expected) => {
    expect(formatRough(value)).toBe(expected);
  });
});

describe("formatRange", () => {
  it("is a range, never a single promise", () => {
    expect(formatRange(20, 60)).toBe("entre 20 s et 1 min");
    expect(formatRange(20, 20.2)).toBe("environ 20 s");
  });

  it("is nothing when an end is missing", () => {
    expect(formatRange(null, 10)).toBeNull();
    expect(formatRange(10, null)).toBeNull();
    expect(formatRange(undefined, undefined)).toBeNull();
  });
});
