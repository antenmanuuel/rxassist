import "server-only";

import { connection } from "next/server";

import { api } from "./api/client";
import type { components } from "./api/schema";

const TIMEOUT_MS = 2000;

export type Writer = components["schemas"]["WriterInfo"];

/** Which AI writes the answers, or null if the API does not say. */
export async function getWriter(): Promise<Writer | null> {
  // Read for each request, because the API can be restarted with another key.
  await connection();
  try {
    const { data } = await api.GET("/api/v1/writer", {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    return data ?? null;
  } catch {
    return null;
  }
}
