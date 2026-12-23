"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import type {
  MedicationFilters as Filters,
  MedicationList as List,
} from "@/lib/labels";
import { toQuery } from "@/lib/medication-filters";
import { readQuestion } from "@/lib/search";
import { useHash } from "@/lib/use-hash";

import { CategoryBadge } from "./category-badge";
import { MedicationFilters } from "./medication-filters";
import { MedicationSearch } from "./medication-search";

type Outcome = { key: string; list: List | null };

export function MedicationList({
  everything,
  filters,
  manufacturers,
}: {
  /** What the filters leave, before searching. */
  everything: List;
  filters: Filters;
  manufacturers: { name: string; label_count: number }[];
}) {
  const hash = useHash();
  const term = readQuestion(hash);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const applied = JSON.stringify(toQuery(filters));
  const key = `${applied} ${term}`;

  useEffect(() => {
    if (!term) return;
    const controller = new AbortController();
    async function load() {
      let list: List | null = null;
      try {
        const response = await fetch("/api/medications/list", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ search: term, filters: JSON.parse(applied) }),
          signal: controller.signal,
        });
        if (response.ok) list = await response.json();
      } catch {
        // Shown as a failed search below.
      }
      if (!controller.signal.aborted) setOutcome({ key, list });
    }
    void load();
    return () => controller.abort();
  }, [key, term, applied]);

  const found = outcome?.key === key ? outcome : null;
  const list = term ? found?.list : everything;
  return (
    <>
      <div className="mt-8 max-w-2xl">
        <MedicationSearch key={term} defaultValue={term} />
      </div>
      <MedicationFilters
        hash={hash}
        filters={filters}
        manufacturers={manufacturers}
      />
      {list ? (
        <Results
          list={list}
          term={term}
          filtered={Object.keys(filters).length > 0}
        />
      ) : (
        <p role="status" className="mt-12 text-lg text-muted">
          {found
            ? "The search did not work. Reload the page to try again."
            : "Searching…"}
        </p>
      )}
    </>
  );
}

const SeeAll = () => (
  <Link
    href="/medications"
    className="font-semibold text-accent hover:underline"
  >
    See all medications
  </Link>
);

function Results({
  list,
  term,
  filtered,
}: {
  list: List;
  term: string;
  filtered: boolean;
}) {
  const { items, total } = list;
  if (items.length === 0) {
    return (
      <>
        <p className="mt-12 max-w-2xl text-xl leading-relaxed">
          {filtered ? (
            <>
              No medication here matches {term && `“${term}” with `}these
              filters. <SeeAll />
            </>
          ) : term ? (
            <>
              No medication here matches “{term}”. RxAssist holds only a small
              set of labels so far. <SeeAll />
            </>
          ) : (
            "No labels are loaded yet. The README explains how to load the example labels."
          )}
        </p>
      </>
    );
  }

  return (
    <>
      <p className="mt-8 text-lg font-semibold">
        {total === 1 ? "1 medication" : `${total} medications`}
      </p>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {items.map(({ rxcui, name, label_count, categories, brands }) => (
          <li key={rxcui}>
            <Link
              href={`/medications/${rxcui}`}
              className="flex h-full min-h-40 flex-col justify-between gap-6 rounded-3xl bg-tint p-6 transition-colors duration-200 hover:bg-accent hover:text-on-accent focus-visible:bg-accent focus-visible:text-on-accent"
            >
              <span>
                <span className="block text-2xl leading-tight font-extrabold tracking-[-0.03em] [overflow-wrap:anywhere] first-letter:uppercase sm:text-3xl">
                  {name}
                </span>
                {brands.length > 0 && (
                  <span className="mt-1.5 block text-lg">
                    {brands.join(", ")}
                  </span>
                )}
              </span>
              <span className="flex flex-wrap items-center gap-2">
                {categories.map((item) => (
                  <CategoryBadge key={item} category={item} />
                ))}
                <span className="ml-auto">
                  {label_count} {filtered && "matching "}
                  {label_count === 1 ? "label" : "labels"}
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {total > items.length && (
        <p className="mt-6 text-lg text-muted">
          Showing {items.length} of {total}. Search to narrow the list.
        </p>
      )}
    </>
  );
}
