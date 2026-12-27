"use client";

import { readQuestion } from "@/lib/search";
import { useHash } from "@/lib/use-hash";

import { MedicationSearch } from "./medication-search";

/**
 * The search box above the list. It is apart from the list, which arrives later and would
 * otherwise replace the box while someone is typing.
 */
export function MedicationListSearch() {
  const term = readQuestion(useHash());
  return <MedicationSearch key={term} defaultValue={term} />;
}
