import { api } from "@/lib/api/client";

const TIMEOUT_MS = 35_000; // The server stops a tool after 30 seconds.

/** Runs one MCP tool. POST keeps symptoms and ZIP codes out of addresses. */
export async function POST(request: Request) {
  // All visitors share one limit. Other websites can send plain forms here, but not JSON.
  if (!request.headers.get("content-type")?.startsWith("application/json")) {
    return Response.json({ error: "Send JSON" }, { status: 415 });
  }
  const body: unknown = await request.json().catch(() => null);
  const { name, arguments: args } = (body ?? {}) as Record<string, unknown>;
  if (typeof name !== "string" || typeof args !== "object" || !args) {
    return Response.json({ error: "Choose a tool" }, { status: 400 });
  }
  try {
    const { data, response } = await api.POST("/api/v1/tools/call", {
      body: { name, arguments: args as Record<string, unknown> },
      signal: AbortSignal.any([
        request.signal,
        AbortSignal.timeout(TIMEOUT_MS),
      ]),
    });
    if (!data) throw new Error(`API returned ${response.status}`);
    return Response.json(data, { headers: { "Cache-Control": "no-store" } });
  } catch {
    return Response.json({ error: "Tools are unavailable" }, { status: 503 });
  }
}
