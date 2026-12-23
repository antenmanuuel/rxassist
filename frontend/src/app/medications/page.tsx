import type { Metadata } from "next";
import { Suspense } from "react";

import { MedicationList } from "@/components/medication-list";
import { MedicationSearch } from "@/components/medication-search";
import { listManufacturers, listMedications } from "@/lib/labels";
import { readFilters } from "@/lib/medication-filters";

export const metadata: Metadata = { title: "Medications" };

type Props = Pick<PageProps<"/medications">, "searchParams">;

export default function MedicationsPage({
  searchParams,
}: PageProps<"/medications">) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <h1 className="text-5xl font-extrabold tracking-[-0.045em] sm:text-7xl">
        Medications
      </h1>
      <Suspense
        fallback={
          <>
            <div className="mt-8 max-w-2xl">
              <MedicationSearch />
            </div>
            <p className="mt-12 text-lg text-muted">Loading…</p>
          </>
        }
      >
        <Results searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

/** Only the filters are in the address. The browser adds the text that someone typed. */
async function Results({ searchParams }: Props) {
  const filters = readFilters(await searchParams);
  const [everything, manufacturers] = await Promise.all([
    listMedications("", filters),
    listManufacturers(),
  ]);
  return (
    <MedicationList
      everything={everything}
      filters={filters}
      manufacturers={manufacturers}
    />
  );
}
