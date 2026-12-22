import { render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";

import { MedicationFilters } from "./medication-filters";

vi.mock("next/form", () => ({
  default: (props: React.ComponentProps<"form">) => <form {...props} />,
}));

const manufacturers = [{ name: "CVS", label_count: 18 }];

test("applying a filter keeps the search and the type", () => {
  render(
    <MedicationFilters
      search="pain"
      filters={{ category: "otc", kind: "store", manufacturer: "CVS" }}
      manufacturers={manufacturers}
    />,
  );
  const form = screen.getByRole<HTMLFormElement>("form");
  expect(Object.fromEntries(new FormData(form))).toEqual({
    search: "pain",
    type: "otc",
    kind: "store",
    form: "",
    manufacturer: "CVS",
  });
  // Changing the type keeps the filters, and clearing them keeps the type.
  expect(screen.getByRole("link", { name: "Prescription" })).toHaveAttribute(
    "href",
    "/medications?search=pain&type=prescription&kind=store&manufacturer=CVS",
  );
  expect(screen.getByRole("link", { name: "Clear filters" })).toHaveAttribute(
    "href",
    "/medications?search=pain&type=otc",
  );
});

test("there is nothing to clear without a filter", () => {
  render(
    <MedicationFilters search="" filters={{}} manufacturers={manufacturers} />,
  );
  expect(screen.queryByRole("link", { name: "Clear filters" })).toBeNull();
});
