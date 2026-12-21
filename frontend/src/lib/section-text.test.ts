import { expect, test } from "vitest";

import { toBlocks } from "./section-text";

test("keeps paragraphs and lists as text", () => {
  expect(toBlocks("One\n\n• a\n• b")).toEqual([
    { kind: "text", text: "One" },
    { kind: "text", text: "• a\n• b" },
  ]);
});

test("turns rows into a table and keeps the caption and empty cells", () => {
  expect(toBlocks("Table 1\nDose | Drug | Placebo\n5 mg |  | 3%")).toEqual([
    { kind: "text", text: "Table 1" },
    {
      kind: "table",
      rows: [
        ["Dose", "Drug", "Placebo"],
        ["5 mg", "", "3%"],
      ],
    },
  ]);
});

test("does not guess the column of a value in a shorter row", () => {
  const [table] = toBlocks("a | b | c\n1 | 2\nNote");
  expect(table).toEqual({
    kind: "table",
    rows: [["a", "b", "c"], ["1 | 2"], ["Note"]],
  });
});
