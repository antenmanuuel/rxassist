import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { CategoryBadge } from "@/components/category-badge";
import { describeProducts, formatDate } from "@/lib/format";
import { getMedication } from "@/lib/labels";

type Props = PageProps<"/medications/[rxcui]">;

export const metadata: Metadata = { title: "Medication" };

export default function MedicationPage({ params }: Props) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <Suspense fallback={<p className="text-lg text-muted">Loading…</p>}>
        <Medication params={params} />
      </Suspense>
    </main>
  );
}

async function Medication({ params }: Pick<Props, "params">) {
  const medication = await getMedication((await params).rxcui);
  if (!medication) notFound();

  return (
    <>
      <h1 className="text-5xl font-extrabold tracking-[-0.045em] [overflow-wrap:anywhere] first-letter:uppercase sm:text-7xl">
        {medication.name}
      </h1>
      <p className="mt-5 max-w-2xl text-lg leading-relaxed text-muted sm:text-xl">
        Each label belongs to one manufacturer’s products. Choose the one that
        matches the form and strength you mean.
      </p>
      <ul className="mt-12 space-y-3">
        {medication.labels.map((label) => (
          <li key={label.set_id}>
            <Link
              href={`/labels/${label.set_id}`}
              className="group grid gap-x-10 gap-y-4 rounded-3xl bg-tint p-6 transition-colors duration-200 hover:bg-accent hover:text-on-accent focus-visible:bg-accent focus-visible:text-on-accent sm:p-8 md:grid-cols-[1fr_1fr_10rem] md:items-center"
            >
              <span>
                <span className="block text-2xl font-bold tracking-[-0.02em]">
                  {label.title}
                </span>
                <span className="mt-1 mb-3 block text-lg">
                  {label.manufacturer}
                </span>
                <CategoryBadge category={label.category} />
              </span>
              <span className="text-lg">
                {describeProducts(label.products).map((line) => (
                  <span key={line} className="block">
                    {line}
                  </span>
                ))}
              </span>
              <span className="text-muted group-hover:text-on-accent group-focus-visible:text-on-accent md:text-right">
                {formatDate(label.effective_date)}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
