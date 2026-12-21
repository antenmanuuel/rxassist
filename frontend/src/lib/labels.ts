import "server-only";

import { cache } from "react";

import { api } from "./api/client";
import type { components } from "./api/schema";

const TIMEOUT_MS = 5000;

export type MedicationList = components["schemas"]["MedicationList"];
export type MedicationDetail = components["schemas"]["MedicationDetail"];
export type LabelDetail = components["schemas"]["LabelDetail"];
export type Product = components["schemas"]["ProductItem"];
export type Section = components["schemas"]["SectionItem"];

type Result<T> = { data?: T; response: Response };

/** Returns null for "not found". Any other failure goes to the error page. */
function read<T>({ data, response }: Result<T>): T | null {
  // 422 means the address holds something that cannot be an ID or version.
  if (response.status === 404 || response.status === 422) return null;
  if (data === undefined) throw new Error(`API returned ${response.status}`);
  return data;
}

const signal = () => AbortSignal.timeout(TIMEOUT_MS);

export async function listMedications(search: string): Promise<MedicationList> {
  const query = { search: search.slice(0, 100) || undefined, limit: 100 };
  const list = read(
    await api.GET("/api/v1/medications", {
      params: { query },
      signal: signal(),
    }),
  );
  return list ?? { items: [], total: 0 };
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
