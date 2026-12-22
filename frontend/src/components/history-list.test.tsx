import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { act } from "react";
import { afterEach, expect, test, vi } from "vitest";

import { record, setEnabled } from "@/lib/history";

import { HistoryList } from "./history-list";

afterEach(() => {
  act(() => setEnabled(false));
  vi.restoreAllMocks();
});

test("off by default, and turning it on starts an empty history", async () => {
  render(<HistoryList />);
  const toggle = screen.getByRole("switch", {
    name: /Keep my questions in this browser/,
  });
  expect(toggle).not.toBeChecked();
  await userEvent.click(toggle);
  expect(toggle).toBeChecked();
  expect(screen.getByText(/Nothing yet/)).toBeVisible();
});

test("questions can be searched, renamed and deleted", async () => {
  act(() => {
    setEnabled(true);
    record("Can metformin cause a rash?");
    record("Is lisinopril safe in pregnancy?");
  });
  render(<HistoryList />);

  await userEvent.type(screen.getByRole("searchbox"), "rash");
  expect(screen.getAllByRole("listitem")).toHaveLength(1);
  await userEvent.clear(screen.getByRole("searchbox"));

  await userEvent.click(
    screen.getByRole("button", { name: "Rename Can metformin cause a rash?" }),
  );
  const name = screen.getByRole("textbox", { name: "New name" });
  await userEvent.clear(name);
  await userEvent.type(name, "Rash{Enter}");
  // The new name links to the question it stands for.
  expect(screen.getByRole("link", { name: "Rash" })).toHaveAttribute(
    "href",
    expect.stringContaining("metformin"),
  );

  await userEvent.click(screen.getByRole("button", { name: "Delete Rash" }));
  expect(screen.getAllByRole("listitem")).toHaveLength(1);

  vi.spyOn(window, "confirm").mockReturnValue(true);
  await userEvent.click(screen.getByRole("button", { name: "Delete all" }));
  expect(screen.queryByRole("listitem")).toBeNull();
});

test("turning it off deletes the questions", async () => {
  act(() => {
    setEnabled(true);
    record("Can metformin cause a rash?");
  });
  render(<HistoryList />);
  await userEvent.click(screen.getByRole("switch"));
  expect(screen.queryByText("Can metformin cause a rash?")).toBeNull();
  expect(localStorage.length).toBe(0);
});
