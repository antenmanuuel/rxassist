import { listMedications } from "@/lib/labels";

/**
 * Suggestions for the search box. The browser never calls the RxAssist API itself.
 *
 * POST, because the text can be the start of a question about someone's health, and
 * addresses end up in logs.
 */
export async function POST(request: Request) {
  const body: unknown = await request.json().catch(() => null);
  const { search } = (body ?? {}) as Record<string, unknown>;
  if (typeof search !== "string" || !search.trim()) return Response.json([]);
  try {
    const { items } = await listMedications(search.trim());
    return Response.json(
      items.slice(0, 6).map(({ rxcui, name }) => ({ rxcui, name })),
    );
  } catch {
    return Response.json({ error: "Search is unavailable" }, { status: 503 });
  }
}
