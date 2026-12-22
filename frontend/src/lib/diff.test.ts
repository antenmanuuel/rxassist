import { expect, test } from "vitest";

import { compareSections, diffWords, trimSame } from "./diff";
import type { Section } from "./labels";

test("shows the words removed and added, keeping the rest", () => {
  expect(
    diffWords(
      "Take one tablet daily with food.",
      "Take two tablets daily with food or milk.",
    ),
  ).toEqual([
    { kind: "same", text: "Take " },
    { kind: "removed", text: "one tablet" },
    { kind: "added", text: "two tablets" },
    { kind: "same", text: " daily with " },
    { kind: "removed", text: "food." },
    { kind: "added", text: "food or milk." },
  ]);
});

test("joining the parts gives back each version", () => {
  const before = "A\nB  C D\n\nE";
  const after = "A\nX C D\n\nE F";
  const parts = diffWords(before, after)!;
  const join = (skip: string) =>
    parts
      .filter((part) => part.kind !== skip)
      .map((part) => part.text)
      .join("");
  expect(join("added")).toBe(before);
  expect(join("removed")).toBe(after);
});

test("gives up on a huge rewrite instead of freezing", () => {
  const words = (n: number, word: string) => Array(n).fill(word).join(" ");
  expect(diffWords(words(3000, "old"), words(3000, "new"))).toBeNull();
});

test("long unchanged text keeps only the words near a change", () => {
  const long = Array.from({ length: 100 }, (_, i) => `w${i}`).join(" ");
  const parts = trimSame(
    [
      { kind: "same", text: `${long} ` },
      { kind: "added", text: "new" },
      { kind: "same", text: ` ${long}` },
    ],
    3,
  );
  expect(parts[0].text).toBe("… w97 w98 w99 ");
  expect(parts[2].text).toBe(" w0 w1 w2 …");
});

const section = (
  position: number,
  title: string,
  text: string,
  number: string | null = null,
): Section => ({
  position,
  parent_position: null,
  depth: 0,
  loinc_code: null,
  number,
  title,
  text,
});

test("sections are paired by title even when their numbers move", () => {
  const before = [
    section(1, "Warnings", "Old warning.", "5"),
    section(2, "Storage", "Keep cool."),
    section(3, "Old section", "Gone."),
    section(4, "H. pyloriEradication", "Same."),
  ];
  const after = [
    section(1, "Boxed warning", "New."),
    section(2, "WARNINGS", "New warning.", "6"),
    section(3, "Storage", "Keep cool."),
    section(4, "H. pylori Eradication", "Same."),
  ];
  expect(
    compareSections(before, after).map((c) => [c.status, c.heading]),
  ).toEqual([
    ["added", "Boxed warning"],
    ["changed", "6 WARNINGS"],
    ["same", "Storage"],
    ["same", "H. pylori Eradication"],
    ["removed", "Old section"],
  ]);
});
