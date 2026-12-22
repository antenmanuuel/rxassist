import { expect, test } from "vitest";

import { readFilters, toQuery } from "./medication-filters";

test("reads known filters and leaves out the rest", () => {
  expect(
    readFilters({
      type: "otc",
      kind: "store",
      form: "tablet",
      manufacturer: " CVS ",
    }),
  ).toEqual({
    category: "otc",
    kind: "store",
    form: "tablet",
    manufacturer: "CVS",
  });
  // "Any" sends an empty value, and anyone can edit an address.
  expect(
    readFilters({
      type: "free",
      kind: "",
      form: "toString",
      manufacturer: ["a", "b"],
    }),
  ).toEqual({});
});

test("filters survive a round trip through the address", () => {
  const filters = { category: "otc", kind: "brand", form: "skin" } as const;
  const query = toQuery("itch", filters);
  expect(query).toEqual({
    search: "itch",
    type: "otc",
    kind: "brand",
    form: "skin",
  });
  expect(readFilters(query)).toEqual(filters);
  expect(toQuery("", {})).toEqual({});
});
