import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import { MedicationFilters } from "./medication-filters";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const manufacturers = [{ name: "CVS", label_count: 18 }];

test("applying a filter keeps the search and the type", async () => {
  render(
    <MedicationFilters
      hash="#pain"
      filters={{ category: "otc", kind: "store", manufacturer: "CVS" }}
      manufacturers={manufacturers}
    />,
  );
  await userEvent.selectOptions(screen.getByLabelText("Form"), "tablet");
  await userEvent.click(screen.getByRole("button", { name: "Apply" }));
  expect(push).toHaveBeenCalledExactlyOnceWith(
    "/medications?type=otc&kind=store&form=tablet&manufacturer=CVS#pain",
  );
  // Changing the type keeps the filters, and clearing them keeps the type.
  expect(screen.getByRole("link", { name: "Prescription" })).toHaveAttribute(
    "href",
    "/medications?type=prescription&kind=store&manufacturer=CVS#pain",
  );
  expect(screen.getByRole("link", { name: "Clear filters" })).toHaveAttribute(
    "href",
    "/medications?type=otc#pain",
  );
});

test("there is nothing to clear without a filter", () => {
  render(
    <MedicationFilters hash="" filters={{}} manufacturers={manufacturers} />,
  );
  expect(screen.queryByRole("link", { name: "Clear filters" })).toBeNull();
});
