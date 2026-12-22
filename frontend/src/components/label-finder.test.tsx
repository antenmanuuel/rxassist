import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { findRanges } from "@/lib/find";

import { LabelFinder } from "./label-finder";

function Page() {
  return (
    <>
      <LabelFinder targetId="text" />
      <article id="text">
        <p>Bleeding risk. Tell your doctor about bleeding.</p>
        <p>
          Signs of <b>BLEEDING</b> include bruising.
        </p>
      </article>
    </>
  );
}

test("finds every match, ignoring case, in reading order", () => {
  render(<Page />);
  const ranges = findRanges(document.getElementById("text")!, "bleeding");
  expect(ranges.map((range) => range.toString())).toEqual([
    "Bleeding",
    "bleeding",
    "BLEEDING",
  ]);
  // One letter would match almost everything.
  expect(findRanges(document.body, "b")).toEqual([]);
});

test("counts matches and steps through them, wrapping around", async () => {
  // jsdom draws nothing, so only the count and the order can be checked here.
  Range.prototype.getBoundingClientRect = () => new DOMRect(0, 300, 10, 10);
  render(<Page />);
  const box = screen.getByRole("searchbox", { name: "Find in this label" });

  await userEvent.type(box, "bleeding");
  expect(screen.getByRole("status")).toHaveTextContent("1 of 3");
  await userEvent.keyboard("{Enter}{Enter}");
  expect(screen.getByRole("status")).toHaveTextContent("3 of 3");
  await userEvent.click(screen.getByRole("button", { name: "Next match" }));
  expect(screen.getByRole("status")).toHaveTextContent("1 of 3");
  await userEvent.keyboard("{Shift>}{Enter}{/Shift}");
  expect(screen.getByRole("status")).toHaveTextContent("3 of 3");

  await userEvent.clear(box);
  await userEvent.type(box, "aspirin");
  expect(screen.getByRole("status")).toHaveTextContent("No matches");
  expect(screen.getByRole("button", { name: "Next match" })).toBeDisabled();
});
