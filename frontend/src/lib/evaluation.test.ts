import { expect, test } from "vitest";

import {
  current,
  currentSearch,
  dollars,
  evaluation,
  judgedRun,
  percent,
  reasonName,
  runTitle,
} from "./evaluation";

test("the saved results have the shape the page reads", () => {
  const runs = new Set(evaluation.answerRuns.map((run) => run.id));
  expect(runs.size).toBe(evaluation.answerRuns.length);
  for (const failure of evaluation.failures) {
    expect(runs).toContain(failure.run);
    expect(failure.question).toBeTruthy();
  }
  for (const run of evaluation.searchRuns) {
    for (const method of run.methods) {
      expect(method.recall_at_5).toBeGreaterThanOrEqual(0);
      expect(method.recall_at_5).toBeLessThanOrEqual(1);
      for (const id of method.missed)
        expect(evaluation.missedText[id]).toBeTruthy();
    }
  }
});

test("the current settings and the judged runs can be found", () => {
  expect(current("validation")?.pipeline).toBe("workflow");
  expect(judgedRun("validation", "Sonnet 5.6")?.judge).toBe("Opus 5.6");
  // The headline numbers. Without this run they would silently disappear.
  expect(current("test")?.judge).toBe("Opus 5.6");
  expect(runTitle(current("comparison")!)).toBe(
    "Sonnet 5.6, workflow, Comparison",
  );
});

test("shows the search with every label loaded and the assistant run", () => {
  expect(currentSearch("validation")?.source).toContain("137-labels");
  const { summary, misses } = evaluation.assistantRun;
  expect(misses).toHaveLength(summary.questions - summary.right_tools);
});

test("numbers are written the way people read them", () => {
  expect(percent(0.9615)).toBe("96%");
  expect(percent(null)).toBe("Not measured");
  expect(dollars(0.01134)).toBe("$0.011");
  expect(dollars(0.00054)).toBe("$0.0005");
  expect(reasonName("quote_not_found")).toBe(
    "the quote is not in the cited passage",
  );
  expect(reasonName("something_new")).toBe("something new");
});
