import { NextResponse, type NextRequest } from "next/server";

import { getLabel, getMedication } from "@/lib/labels";

/**
 * Answers with status 404 when a label or medication is not stored. The pages cannot do
 * this: their first part is sent, with status 200, before they ask the API.
 */
export async function proxy(request: NextRequest) {
  const { pathname, searchParams } = request.nextUrl;
  const [, kind, id, subpage] = pathname.split("/");
  const version = subpage ? null : searchParams.get("version");
  try {
    const found =
      kind === "labels"
        ? await getLabel(id, version === null ? undefined : Number(version))
        : await getMedication(id);
    if (found) return NextResponse.next();
  } catch {
    // The page meets the same problem and shows the error page.
    return NextResponse.next();
  }
  // No page has this address, so Next.js shows not-found.tsx.
  return NextResponse.rewrite(new URL("/not-stored", request.url), {
    status: 404,
  });
}

export const config = {
  // Links inside the app send "rsc" and show the same page without a visible status, so
  // they do not need a second request to the API.
  matcher: [
    {
      source: "/labels/:path+",
      missing: [{ type: "header", key: "rsc" }],
    },
    {
      source: "/medications/:path+",
      missing: [{ type: "header", key: "rsc" }],
    },
  ],
};
