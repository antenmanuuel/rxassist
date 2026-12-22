import { nearestStores, type Place } from "@/lib/labels";

function readPlace(body: unknown): Place | null {
  const { latitude, longitude, postal_code } = (body ?? {}) as Record<
    string,
    unknown
  >;
  if (typeof latitude === "number" && typeof longitude === "number") {
    return { latitude, longitude };
  }
  if (typeof postal_code === "string" && /^[0-9]{5}$/.test(postal_code)) {
    return { postal_code };
  }
  return null;
}

/** Stores near a place. POST, so that the place is not part of an address. */
export async function POST(request: Request) {
  const place = readPlace(await request.json().catch(() => null));
  if (!place) {
    return Response.json(
      { error: "Send a location or a five-digit ZIP code" },
      { status: 400 },
    );
  }
  try {
    // null when no store is known near the ZIP code. A normal answer, so not an error.
    return Response.json(await nearestStores(place));
  } catch {
    return Response.json({ error: "Stores are unavailable" }, { status: 503 });
  }
}
