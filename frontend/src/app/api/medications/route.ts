import type { NextRequest } from "next/server";

import { listMedications } from "@/lib/labels";

/** Suggestions for the search box. The browser never calls the RxAssist API itself. */
export async function GET(request: NextRequest) {
  const search = request.nextUrl.searchParams.get("search")?.trim() ?? "";
  if (!search) return Response.json([]);
  try {
    const { items } = await listMedications(search);
    return Response.json(
      items.slice(0, 6).map(({ rxcui, name }) => ({ rxcui, name })),
    );
  } catch {
    return Response.json({ error: "Search is unavailable" }, { status: 503 });
  }
}
