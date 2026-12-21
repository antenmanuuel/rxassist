"use client";

import { usePathname } from "next/navigation";

import { MedicationSearch } from "./medication-search";

/** Search in the top bar, except on pages that already have a large search box. */
export function HeaderSearch() {
  const pathname = usePathname();
  if (pathname === "/" || pathname === "/medications") return null;
  return <MedicationSearch compact />;
}
