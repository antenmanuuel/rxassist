import "server-only";

import { api } from "./api/client";
import type { components } from "./api/schema";

const TIMEOUT_MS = 5000;

export type DatabaseStatus =
  components["schemas"]["ReadinessChecks"]["database"];

export type SystemStatus =
  | { api: "running"; database: DatabaseStatus; wordSearch: boolean }
  | { api: "unavailable" };

export async function getSystemStatus(): Promise<SystemStatus> {
  try {
    const { data, error } = await api.GET("/ready", {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    // A 503 is still a useful answer: it says which dependency is down.
    const checks = (data ?? error)?.checks;
    if (!checks) return { api: "unavailable" };
    const { database, word_search } = checks;
    return { api: "running", database, wordSearch: word_search === "ok" };
  } catch {
    return { api: "unavailable" };
  }
}
