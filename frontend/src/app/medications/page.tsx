import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { MedicationSearch } from "@/components/medication-search";
import { listMedications } from "@/lib/labels";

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
  const { items, total } = await listMedications(term);

  if (items.length === 0) {
    return (
      <p className="mt-12 max-w-2xl text-xl leading-relaxed">
        {term ? (
          <>
            No medication here matches “{term}”. RxAssist holds only a small set
            of labels so far.{" "}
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
    );
  }

  return (
    <>
      <ul className="mt-12 grid gap-3 sm:grid-cols-2 sm:gap-4">
        {items.map(({ rxcui, name, label_count }) => (
          <li key={rxcui}>
            <Link
              href={`/medications/${rxcui}`}
              className="flex min-h-36 flex-col justify-between gap-6 rounded-3xl bg-tint p-6 transition-colors duration-200 hover:bg-accent hover:text-on-accent focus-visible:bg-accent focus-visible:text-on-accent sm:min-h-48 sm:p-8"
            >
              <span className="text-3xl font-extrabold tracking-[-0.035em] [overflow-wrap:anywhere] first-letter:uppercase lg:text-5xl">
                {name}
              </span>
              <span>
                {label_count === 1 ? "1 label" : `${label_count} labels`}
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
