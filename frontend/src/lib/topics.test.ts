import { expect, test } from "vitest";

import type { Section } from "./labels";
import { topicSections } from "./topics";

const section = (
  position: number,
  depth: number,
  loinc_code: string | null = null,
): Section => ({
  position,
  parent_position: null,
  depth,
  loinc_code,
  number: null,
  title: `Section ${position}`,
  text: "",
});

test("a topic brings its subsections and stops at the next section", () => {
  const sections = [
    section(1, 0, "34067-9"),
    section(2, 0, "43685-7"),
    section(3, 1),
    section(4, 2),
    section(5, 0, "34084-4"),
  ];
  expect(topicSections(sections, "warnings").map((s) => s.position)).toEqual([
    2, 3, 4,
  ]);
  // The last section runs to the end.
  expect(topicSections(sections, "effects").map((s) => s.position)).toEqual([
    5,
  ]);
  expect(topicSections(sections, "storage")).toEqual([]);
});

test("Drug Facts use their own codes for the same topic", () => {
  const facts = [section(1, 0, "34071-1"), section(2, 0, "50570-1")];
  expect(topicSections(facts, "warnings").map((s) => s.position)).toEqual([1]);
  expect(topicSections(facts, "avoid").map((s) => s.position)).toEqual([2]);
});
