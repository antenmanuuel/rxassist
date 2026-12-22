import { expect, test } from "vitest";

import { storesFor } from "./stores";

test("a store brand is only sold by its own store", () => {
  const [store, ...others] = storesFor("Allergy Relief", "WALGREENS CO.", [
    "cetirizine",
  ]);
  expect(others).toEqual([]);
  expect(store).toEqual({
    name: "Walgreens",
    stock: "https://www.walgreens.com/search/results.jsp?Ntt=cetirizine",
    map: "https://www.google.com/maps/search/?api=1&query=Walgreens%20near%20me",
  });
});

test("a name brand is looked up by its name at every store", () => {
  const links = storesFor("Tylenol PM, Tylenol", "Kenvue Brands LLC", ["x"]);
  expect(links.map(({ name }) => name)).toEqual([
    "CVS",
    "Walgreens",
    "Walmart",
  ]);
  expect(links[2]!.stock).toBe("https://www.walmart.com/search?q=Tylenol%20PM");
});
