import { listMedications } from "@/lib/labels";
import { readFilters } from "@/lib/medication-filters";

/**
 * The medications that match a text, for the medications page.
 *
 * POST, because people may type about their health, and addresses end up in logs.
 */
export async function POST(request: Request) {
  const body: unknown = await request.json().catch(() => null);
  const { search, filters } = (body ?? {}) as Record<string, unknown>;
  if (typeof search !== "string" || !search.trim()) {
    return Response.json({ error: "Enter a medication" }, { status: 400 });
  }
  try {
    return Response.json(
      await listMedications(
        search.trim(),
        readFilters((filters ?? {}) as Record<string, string>),
      ),
    );
  } catch {
    return Response.json({ error: "Search is unavailable" }, { status: 503 });
  }
}
