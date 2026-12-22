import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import {
  ChosenLabel,
  chooseTopic,
  LabelComparison,
} from "@/components/label-comparison";
import { MedicationSearch } from "@/components/medication-search";
import {
  getLabel,
  getMedication,
  getSections,
  type LabelDetail,
} from "@/lib/labels";

export const metadata: Metadata = { title: "Compare labels" };

type Props = PageProps<"/compare">;
const SLOTS = ["a", "b"] as const;
type Slot = (typeof SLOTS)[number];

export default function ComparePage(props: Props) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <h1 className="text-5xl font-extrabold tracking-[-0.045em] sm:text-7xl">
        Compare two labels
      </h1>
      <p className="mt-5 max-w-2xl text-xl text-muted">
        The same part of two labels side by side, such as their warnings or
        interactions, with a link to each one.
      </p>
      <Suspense fallback={<p className="mt-12 text-lg text-muted">Loading…</p>}>
        <Comparison {...props} />
      </Suspense>
    </main>
  );
}

async function Comparison({ searchParams }: Props) {
  const params = await searchParams;
  const read = (key: string) => {
    const value = params[key];
    return typeof value === "string" && value ? value : undefined;
  };
  const labels = await Promise.all(
    SLOTS.map((slot) => {
      const id = read(slot);
      return id ? getLabel(id) : null;
    }),
  );
  const pick = SLOTS.find((slot) => slot === read("pick"));
  const rxcui = read("rxcui");
  const medication = pick && rxcui ? await getMedication(rxcui) : null;

  /** This comparison with some changes. Choosing a medication is never kept. */
  function href(changes: Partial<Record<Slot | "topic" | "pick", string>>) {
    const query = new URLSearchParams();
    const values = {
      a: labels[0]?.set_id,
      b: labels[1]?.set_id,
      topic: read("topic"),
      ...changes,
    };
    for (const [key, value] of Object.entries(values)) {
      if (value) query.set(key, value);
    }
    return `/compare?${query}`;
  }

  const chosen = labels.filter((label): label is LabelDetail => label !== null);
  const compared =
    chosen.length === 2
      ? await Promise.all(
          chosen.map(async (label) => ({
            label,
            sections:
              (await getSections(label.set_id, label.version))?.items ?? [],
          })),
        )
      : null;
  const topic = compared ? chooseTopic(compared, read("topic")) : undefined;

  return (
    <>
      <div className="mt-12 grid gap-4 md:grid-cols-2">
        {SLOTS.map((slot, index) => {
          const label = labels[index];
          if (label) {
            return (
              <ChosenLabel
                key={slot}
                label={label}
                changeHref={href({ [slot]: "" })}
              />
            );
          }
          return (
            <div key={slot} className="rounded-3xl bg-soft p-6">
              <p className="text-xl font-bold">
                {index === 0 ? "First label" : "Second label"}
              </p>
              <p className="mt-1 mb-4 text-muted">
                Find a medication, then choose one of its labels.
              </p>
              <MedicationSearch
                compact
                pickHref={`${href({ pick: slot })}&rxcui=`}
              />
              {medication && pick === slot && (
                <LabelChoices
                  name={medication.name}
                  labels={medication.labels}
                  hrefFor={(setId) => href({ [slot]: setId })}
                />
              )}
              {pick === slot && rxcui && !medication && (
                <p className="mt-4">No stored medication has that code.</p>
              )}
            </div>
          );
        })}
      </div>

      {compared && topic && (
        <LabelComparison
          compared={compared}
          topic={topic}
          // Both labels are in it, so the query is never empty.
          topicHref={`${href({ topic: "" })}&topic=`}
        />
      )}
    </>
  );
}

function LabelChoices({
  name,
  labels,
  hrefFor,
}: {
  name: string;
  labels: LabelDetail[];
  hrefFor: (setId: string) => string;
}) {
  return (
    <div className="mt-5">
      <p className="font-semibold first-letter:uppercase">Labels for {name}</p>
      <ul className="mt-2 grid gap-2">
        {labels.map((label) => (
          <li key={label.set_id}>
            <Link
              href={hrefFor(label.set_id)}
              className="block rounded-2xl bg-white px-4 py-3 ring-1 ring-line hover:ring-accent"
            >
              <span className="font-semibold">{label.title}</span>
              <span className="block text-sm text-muted">
                {label.manufacturer}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
