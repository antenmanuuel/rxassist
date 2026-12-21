import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";

import { LabelSections } from "./label-sections";

const section = (position: number, changes: object) => ({
  position,
  parent_position: null,
  depth: 0,
  loinc_code: null,
  number: null,
  title: null,
  text: "",
  ...changes,
});

const sections = [
  section(1, { text: "Opening text" }),
  section(2, {
    number: "4",
    title: "CONTRAINDICATIONS",
    loinc_code: "34070-3",
  }),
  section(3, { number: "4.1", title: "Risk", depth: 1, text: "<b>Raw</b>" }),
  section(4, { title: "Bottle, 30 tablets", loinc_code: "51945-4" }),
  section(5, { title: "Bottle, 90 tablets", loinc_code: "51945-4" }),
];

const linksIn = (name: string) =>
  within(screen.getAllByRole("navigation", { name, hidden: true })[0]!)
    .getAllByRole("link", { hidden: true })
    .map((link) => [link.textContent, link.getAttribute("href")]);

test("offers only the questions this label covers", () => {
  render(<LabelSections sections={sections} />);

  expect(linksIn("Common questions")).toEqual([
    ["Who should not take it?", "#section-2"],
  ]);
});

test("lists main sections once, with package pictures together", () => {
  render(<LabelSections sections={sections} />);

  expect(linksIn("Label sections")).toEqual([
    ["Untitled section", "#section-1"],
    ["4Contraindications", "#section-2"],
    ["Package labels", "#section-4"],
  ]);
});

test("shows label text unchanged and never as HTML", () => {
  render(<LabelSections sections={sections} />);

  expect(
    screen.getByRole("heading", { name: "4 CONTRAINDICATIONS" }),
  ).toBeVisible();
  expect(screen.getByText("<b>Raw</b>")).toBeVisible();
});
