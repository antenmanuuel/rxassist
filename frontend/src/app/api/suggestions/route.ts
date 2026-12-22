import { suggestProducts } from "@/lib/labels";
import { MAX_QUESTION } from "@/lib/search";

/** Products for a symptom. POST, so that the question is not part of an address. */
export async function POST(request: Request) {
  const body: unknown = await request.json().catch(() => null);
  const { question } = (body ?? {}) as Record<string, unknown>;
  if (
    typeof question !== "string" ||
    !question.trim() ||
    question.length > MAX_QUESTION
  ) {
    return Response.json({ error: "Enter a question" }, { status: 400 });
  }
  try {
    return Response.json(await suggestProducts(question));
  } catch {
    return Response.json(
      { error: "Suggestions are unavailable" },
      { status: 503 },
    );
  }
}
