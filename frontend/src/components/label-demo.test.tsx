import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { exampleLabel, examples } from "@/content/example-label";

import { LabelDemo } from "./label-demo";

const currentSection = () =>
  within(screen.getByRole("list", { name: "Sections in this label" }))
    .getAllByRole("listitem")
    .filter((item) => item.hasAttribute("aria-current"))
    .map((item) => item.textContent);

test("starts with the first question already answered", () => {
  render(<LabelDemo />);

  expect(screen.getByText("Hypersensitivity to metformin.")).toBeVisible();
  expect(currentSection()).toEqual(["4Contraindications"]);
});

test("choosing a question moves to the section and passage that answer it", async () => {
  render(<LabelDemo />);
  const storage = screen.getByRole("button", {
    name: "How should it be stored?",
  });

  await userEvent.click(storage);

  expect(storage).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByText(/^Store at 20° to 25°C/).tagName).toBe("MARK");
  expect(screen.queryByText("Hypersensitivity to metformin.")).toBeNull();
  expect(currentSection()).toEqual(["16How supplied/storage and handling"]);
});

test("every example points to a section this label has", () => {
  const numbers: number[] = exampleLabel.sections.map(([number]) => number);
  for (const example of examples) expect(numbers).toContain(example.section);
});
