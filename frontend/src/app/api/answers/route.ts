import { api } from "@/lib/api/client";
import { MAX_QUESTION } from "@/lib/search";

/** Passes the answer on while it is made. POST keeps the question out of addresses. */
export async function POST(request: Request) {
  // Each answer costs money. Other websites can send plain forms here, but browsers do not
  // let them send JSON without permission, which this server never gives.
  if (!request.headers.get("content-type")?.startsWith("application/json")) {
    return Response.json({ error: "Send JSON" }, { status: 415 });
  }
  const body: unknown = await request.json().catch(() => null);
  const { question, matchMedication } = (body ?? {}) as Record<string, unknown>;
  if (
    typeof question !== "string" ||
    !question.trim() ||
    question.length > MAX_QUESTION
  ) {
    return Response.json({ error: "Enter a question" }, { status: 400 });
  }
  try {
    const { data, response } = await api.POST("/api/v1/answers", {
      body: { question, match_medication: matchMedication !== false },
      parseAs: "stream",
      // Stops the work when the reader presses "Stop" or leaves.
      signal: request.signal,
    });
    if (!data) throw new Error(`API returned ${response.status}`);
    return new Response(data as unknown as ReadableStream<Uint8Array>, {
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return Response.json({ error: "Answers are unavailable" }, { status: 503 });
  }
}
