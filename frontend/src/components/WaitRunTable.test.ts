import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import WaitRunTable, { type WaitRunRow } from "./WaitRunTable.vue";

const row = (key: string, wait: number | null, run: number | null): WaitRunRow => ({
  key,
  label: "OCR",
  code: key,
  averageWaitSeconds: wait,
  p95WaitSeconds: wait === null ? null : wait * 2,
  maxWaitSeconds: wait === null ? null : wait * 3,
  averageRunSeconds: run,
  p95RunSeconds: run === null ? null : run * 2,
  maxRunSeconds: run === null ? null : run * 3,
});

const mountIt = (rows: WaitRunRow[]) =>
  mount(WaitRunTable, { props: { rows, caption: "c", firstColumn: "Tâche" } });

describe("WaitRunTable", () => {
  it("gives the average, the p95 and the max of the wait and of the run", () => {
    const cells = mountIt([row("ocr", 2, 10)]).findAll("tbody tr")[0].findAll("th, td").map((c) => c.text());

    expect(cells.slice(0, 7)).toEqual(["OCR · ocr", "2,0 s", "4,0 s", "6,0 s", "10,0 s", "20,0 s", "30,0 s"]);
  });

  it("says what slows a task down: the line or the work", () => {
    const wrapper = mountIt([row("queued", 30, 10), row("slow", 1, 20), row("even", 10, 10)]);
    const verdicts = Object.fromEntries(
      wrapper.findAll("tbody tr").map((tr) => [tr.find("code").text(), tr.find(".waitrun__split").text()]),
    );

    expect(verdicts.queued).toContain("Surtout de l'attente (75 %)");
    expect(verdicts.slow).toContain("Surtout de l'exécution (95 %)");
    expect(verdicts.even).toContain("Attente 50 % · exécution 50 %");
  });

  it("puts the tasks that wait the most first", () => {
    const names = mountIt([row("a", 1, 5), row("b", 9, 5), row("c", 4, 5)])
      .findAll("tbody th")
      .map((th) => th.text());

    expect(names).toEqual(["OCR · b", "OCR · c", "OCR · a"]);
  });

  it("writes a dash for a duration that does not exist, not zero", () => {
    const cells = mountIt([row("ocr", null, 10)]).findAll("tbody td").map((c) => c.text());

    expect(cells.slice(0, 3)).toEqual(["—", "—", "—"]);
  });

  it("leaves out a task that never started", () => {
    const wrapper = mountIt([row("never", null, null), row("ocr", 1, 1)]);

    expect(wrapper.findAll("tbody tr")).toHaveLength(1);
  });

  it("gives the split as text for who does not see colours", () => {
    const wrapper = mountIt([row("ocr", 30, 10)]);

    expect(wrapper.find("[role='img']").attributes("aria-label")).toContain("Surtout de l'attente");
  });
});
