import { searchPassages } from "@/lib/labels";
import { isMethod, MAX_QUESTION } from "@/lib/search";

/** Passages for a question. POST, so that the question is not part of an address. */
export async function POST(request: Request) {
  const body: unknown = await request.json().catch(() => null);
  const { question, method, matchMedication } = (body ?? {}) as Record<
    string,
    unknown
  >;
  if (
    typeof question !== "string" ||
    !question.trim() ||
    question.length > MAX_QUESTION ||
    !isMethod(method)
  ) {
    return Response.json({ error: "Enter a question" }, { status: 400 });
  }
  try {
    return Response.json(
      await searchPassages(question, method, matchMedication !== false),
    );
  } catch {
    return Response.json({ error: "Search is unavailable" }, { status: 503 });
  }
}
