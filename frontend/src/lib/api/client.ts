import "server-only";

import createClient from "openapi-fetch";

import type { paths } from "./schema";

export const api = createClient<paths>({
  baseUrl: process.env.RXASSIST_API_URL ?? "http://localhost:8000",
});
