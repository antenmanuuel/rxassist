import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { CategoryBadge } from "@/components/category-badge";
import { MedicationFilters } from "@/components/medication-filters";
import { MedicationSearch } from "@/components/medication-search";
import { listManufacturers, listMedications } from "@/lib/labels";
import { readFilters } from "@/lib/medication-filters";

export const metadata: Metadata = { title: "Medications" };

type Props = Pick<PageProps<"/medications">, "searchParams">;

async function readTerm(searchParams: Props["searchParams"]) {
  const { search } = await searchParams;
  return typeof search === "string" ? search.trim() : "";
}

export default function MedicationsPage({
  searchParams,
}: PageProps<"/medications">) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <h1 className="text-5xl font-extrabold tracking-[-0.045em] sm:text-7xl">
        Medications
      </h1>
      <div className="mt-8 max-w-2xl">
        <Suspense fallback={<MedicationSearch />}>
          <Search searchParams={searchParams} />
        </Suspense>
      </div>
      <Suspense fallback={<p className="mt-12 text-lg text-muted">Loading…</p>}>
        <Results searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

async function Search({ searchParams }: Props) {
  const term = await readTerm(searchParams);
  return <MedicationSearch key={term} defaultValue={term} />;
}

async function Results({ searchParams }: Props) {
  const term = await readTerm(searchParams);
  const filters = readFilters(await searchParams);
  const [{ items, total }, manufacturers] = await Promise.all([
    listMedications(term, filters),
    listManufacturers(),
  ]);
  const filtered = Object.keys(filters).length > 0;
  const controls = (
    <MedicationFilters
      search={term}
      filters={filters}
      manufacturers={manufacturers}
    />
  );

  if (items.length === 0) {
    return (
      <>
        {controls}
        <p className="mt-12 max-w-2xl text-xl leading-relaxed">
          {filtered ? (
            <>
              No medication here matches {term && `“${term}” with `}these
              filters.{" "}
              <Link
                href="/medications"
                className="font-semibold text-accent hover:underline"
              >
                See all medications
              </Link>
            </>
          ) : term ? (
            <>
              No medication here matches “{term}”. RxAssist holds only a small
              set of labels so far.{" "}
              <Link
                href="/medications"
                className="font-semibold text-accent hover:underline"
              >
                See all medications
              </Link>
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
      {controls}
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
