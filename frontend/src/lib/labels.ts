import "server-only";

import { cache } from "react";

import { api } from "./api/client";
import type { components } from "./api/schema";
import type { Method } from "./search";

const TIMEOUT_MS = 5000;

export type Category = components["schemas"]["LabelCategory"];
export type MedicationFilters = Pick<
  components["schemas"]["MedicationSearchRequest"],
  "category" | "kind" | "form" | "manufacturer"
>;
export type MedicationList = components["schemas"]["MedicationList"];
export type MedicationDetail = components["schemas"]["MedicationDetail"];
export type LabelDetail = components["schemas"]["LabelDetail"];
export type Product = components["schemas"]["ProductItem"];
export type Section = components["schemas"]["SectionItem"];
export type Passage = components["schemas"]["PassageItem"];
export type SearchResults = components["schemas"]["SearchResults"];
export type NearbyStore = components["schemas"]["StoreItem"];
export type Suggestions = components["schemas"]["SuggestionList"];

type Result<T> = { data?: T; response: Response };

/** Returns null for "not found". Any other failure goes to the error page. */
function read<T>({ data, response }: Result<T>): T | null {
  // 422 means the address holds something that cannot be an ID or version.
  if (response.status === 404 || response.status === 422) return null;
  if (data === undefined) throw new Error(`API returned ${response.status}`);
  return data;
}

const signal = () => AbortSignal.timeout(TIMEOUT_MS);

export async function listMedications(
  search: string,
  filters: MedicationFilters = {},
): Promise<MedicationList> {
  const body = { search: search.slice(0, 100), ...filters, limit: 100 };
  const list = read(
    await api.POST("/api/v1/medications/search", {
      body,
      signal: signal(),
    }),
  );
  return list ?? { items: [], total: 0 };
}

export async function listManufacturers() {
  const result = await api.GET("/api/v1/manufacturers", { signal: signal() });
  return read(result) ?? [];
}

// cache() lets a page and its title share one request.
export const getMedication = cache(async (rxcui: string) =>
  read(
    await api.GET("/api/v1/medications/{rxcui}", {
      params: { path: { rxcui } },
      signal: signal(),
    }),
  ),
);

export const getLabel = cache(async (setId: string, version?: number) =>
  read(
    await api.GET("/api/v1/labels/{set_id}", {
      params: { path: { set_id: setId }, query: { version } },
      signal: signal(),
    }),
  ),
);

export async function getVersions(setId: string) {
  return read(
    await api.GET("/api/v1/labels/{set_id}/versions", {
      params: { path: { set_id: setId } },
      signal: signal(),
    }),
  );
}

export async function getSections(setId: string, version: number) {
  return read(
    await api.GET("/api/v1/labels/{set_id}/sections", {
      params: { path: { set_id: setId }, query: { version } },
      signal: signal(),
    }),
  );
}

export async function searchPassages(
  question: string,
  method: Method,
  matchMedication: boolean,
): Promise<SearchResults> {
  const { data, response } = await api.POST("/api/v1/search", {
    body: { question, method, match_medication: matchMedication, limit: 5 },
    signal: signal(),
  });
  if (!data) throw new Error(`API returned ${response.status}`);
  return data;
}

export async function suggestProducts(question: string): Promise<Suggestions> {
  const { data, response } = await api.POST("/api/v1/suggestions", {
    body: { question },
    signal: signal(),
  });
  if (!data) throw new Error(`API returned ${response.status}`);
  return data;
}

/** A place from the browser, or a ZIP code. */
export type Place =
  { latitude: number; longitude: number } | { postal_code: string };

/** The closest stores, or null when no store is known near the ZIP code. */
export async function nearestStores(
  place: Place,
): Promise<NearbyStore[] | null> {
  const { data, response } = await api.POST("/api/v1/stores/nearby", {
    body: place,
    signal: signal(),
  });
  if (response.status === 404) return null;
  if (!data) throw new Error(`API returned ${response.status}`);
  return data.items;
}
