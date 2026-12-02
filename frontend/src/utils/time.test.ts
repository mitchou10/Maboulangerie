import { describe, expect, it } from "vitest";

import { formatAgo, formatIn } from "./time";

const now = new Date("2026-12-03T12:00:00Z").getTime();

describe("formatAgo", () => {
  it.each([
    ["2026-12-03T11:59:48Z", "il y a 12 s"],
    ["2026-12-03T11:57:00Z", "il y a 3 min"],
    ["2026-12-03T10:00:00Z", "il y a 2 h"],
    ["2026-11-28T12:00:00Z", "il y a 5 j"],
    ["2026-12-03T12:00:30Z", "il y a 0 s"],
  ])("%s -> %s", (iso, expected) => {
    expect(formatAgo(iso, now)).toBe(expected);
  });
});

describe("formatIn", () => {
  it.each([
    ["2026-12-03T12:00:40Z", "dans 40 s"],
    ["2026-12-03T12:59:00Z", "dans 59 min"],
    ["2026-12-03T15:00:00Z", "dans 3 h"],
    ["2026-12-10T12:00:00Z", "dans 7 j"],
    ["2026-12-03T11:00:00Z", "dans 0 s"],
  ])("%s -> %s", (iso, expected) => {
    expect(formatIn(iso, now)).toBe(expected);
  });
});
