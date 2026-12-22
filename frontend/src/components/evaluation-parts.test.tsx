import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import { Share } from "./evaluation-parts";

test("a share shows its number in text and as a bar", () => {
  render(<Share value={0.914} label="Reranked: correct sections found" />);
  expect(screen.getByText("91%")).toBeVisible();
  expect(
    screen.getByRole("meter", { name: "Reranked: correct sections found" }),
  ).toHaveAttribute("aria-valuenow", "91");
});

test("a share that was not measured says so instead of showing zero", () => {
  render(<Share value={null} label="Not judged" />);
  expect(screen.getByText("Not measured")).toBeVisible();
  expect(screen.queryByRole("meter")).toBeNull();
});
