import "server-only";

import { api } from "./api/client";
import type { components } from "./api/schema";

const TIMEOUT_MS = 5000;

export type DatabaseStatus =
  components["schemas"]["ReadinessChecks"]["database"];

/** How many searches used the cache, or null when it cannot be used. */
export type CacheStatus = components["schemas"]["CacheUse"] | null;

export type SystemStatus =
  | {
      api: "running";
      database: DatabaseStatus;
      wordSearch: boolean;
      cache: CacheStatus;
    }
  | { api: "unavailable" };

export async function getSystemStatus(): Promise<SystemStatus> {
  try {
    const { data, error } = await api.GET("/ready", {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    // A 503 is still a useful answer: it says which dependency is down.
    const body = data ?? error;
    if (!body?.checks) return { api: "unavailable" };
    const { database, word_search } = body.checks;
    return {
      api: "running",
      database,
      wordSearch: word_search === "ok",
      cache: body.cache_use ?? null,
    };
  } catch {
    return { api: "unavailable" };
  }
}
