import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { McpWalkthrough } from "./mcp-walkthrough";

test("each example shows its own real calls", async () => {
  render(<McpWalkthrough />);
  expect(
    screen.getByRole("heading", {
      name: "The assistant calls find_otc_options",
    }),
  ).toBeVisible();

  await userEvent.click(screen.getByRole("tab", { name: "Check a quote" }));

  expect(screen.getByRole("tab", { name: "Check a quote" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  expect(
    screen.getByRole("heading", {
      name: "The assistant calls verify_citation",
    }),
  ).toBeVisible();
  expect(screen.getByText(/^Found\. The quote is in the label/)).toBeVisible();
  expect(screen.getByText(/"found": true/)).not.toBeVisible();
  expect(screen.queryByText(/find_otc_options/)).toBeNull();
});
