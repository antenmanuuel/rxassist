type Store = {
  name: string;
  /** How the store appears in the manufacturer of its own brand. */
  owns: RegExp;
  search: (words: string) => string;
};

const stores: Store[] = [
  {
    name: "CVS",
    owns: /\bcvs\b/i,
    search: (words) => `https://www.cvs.com/search?searchTerm=${words}`,
  },
  {
    name: "Walgreens",
    owns: /walgreen/i,
    search: (words) =>
      `https://www.walgreens.com/search/results.jsp?Ntt=${words}`,
  },
  {
    name: "Walmart",
    owns: /wal-?mart/i,
    search: (words) => `https://www.walmart.com/search?q=${words}`,
  },
];

export type StoreLinks = { name: string; stock: string; map: string };

/** The map app knows where the reader is, so this app never has to. */
export const mapPath = (place: string) =>
  `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(place)}`;

/** Directions from wherever the map app finds the reader. */
export const directionsPath = (address: string) =>
  `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(address)}`;

/** "0.4 miles", or "less than 0.1 miles". */
export function describeDistance(miles: number): string {
  if (miles < 0.1) return "less than 0.1 miles";
  return `${miles < 10 ? miles.toFixed(1) : Math.round(miles)} miles`;
}

/**
 * Where to look for a product. A store brand is sold by its own store only.
 *
 * No store publishes its stock for everyone, so the links lead to the store's own search,
 * where the reader picks a store and sees what it has.
 */
export function storesFor(
  title: string,
  manufacturer: string,
  ingredients: string[],
): StoreLinks[] {
  const own = stores.filter(({ owns }) => owns.test(manufacturer));
  // Store brands have names such as "Allergy Relief", so their ingredient finds them better.
  const words =
    own.length && ingredients.length
      ? ingredients.join(" ")
      : title.split(",")[0]!;
  return (own.length ? own : stores).map(({ name, search }) => ({
    name,
    stock: search(encodeURIComponent(words)),
    map: mapPath(`${name} near me`),
  }));
}
