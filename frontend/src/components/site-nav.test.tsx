import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/assistant" }));

import { SiteNav } from "./site-nav";

test("the menu opens, marks the current page and closes with Escape", async () => {
  render(<SiteNav />);
  const button = screen.getByRole("button", { name: "Menu" });
  await userEvent.click(button);
  expect(button).toHaveAttribute("aria-expanded", "true");
  expect(screen.getByRole("link", { name: "Assistant" })).toHaveAttribute(
    "aria-current",
    "page",
  );

  await userEvent.keyboard("{Escape}");
  expect(button).toHaveAttribute("aria-expanded", "false");
  expect(button).toHaveFocus();
});
