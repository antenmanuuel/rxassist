import { expect, test } from "vitest";

import { describeProducts, formatDate } from "./format";

const product = (dosage_form: string | null, strength: string | null) => ({
  ndc: null,
  name: "Example",
  generic_name: null,
  dosage_form,
  strength,
  routes: [],
});

test("keeps the day the label states", () => {
  expect(formatDate("2026-12-01")).toBe("December 1, 2026");
});

test("groups strengths by form without repeating them", () => {
  expect(
    describeProducts([
      product("TABLET, FILM COATED", "25 mg"),
      product("TABLET, FILM COATED", "50 mg"),
      product("TABLET, FILM COATED", "25 mg"),
      product("SOLUTION", "2.5 mg per 3 mL"),
    ]),
  ).toEqual([
    "Tablet, film coated: 25\u00a0mg, 50\u00a0mg",
    "Solution: 2.5\u00a0mg\u00a0per\u00a03\u00a0mL",
  ]);
});

test("writes micrograms as mcg", () => {
  expect(describeProducts([product("CAPSULE", "13 ug")])).toEqual([
    "Capsule: 13\u00a0mcg",
  ]);
});

test("does not invent missing details", () => {
  expect(describeProducts([product(null, null)])).toEqual(["Form not stated"]);
});

test("sorts strengths by amount", () => {
  const products = ["100 mg", "37.5 mg", "5 mg"].map((strength) =>
    product("TABLET", strength),
  );
  expect(describeProducts(products)).toEqual([
    "Tablet: 5\u00a0mg, 37.5\u00a0mg, 100\u00a0mg",
  ]);
});
