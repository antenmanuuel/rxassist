import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { CategoryBadge } from "@/components/category-badge";
import { LabelSections } from "@/components/label-sections";
import { NearbyStores } from "@/components/nearby-stores";
import { WhereToGet } from "@/components/where-to-get";
import { describeProducts, formatDate } from "@/lib/format";
import { getLabel, getSections, getVersions } from "@/lib/labels";

type Props = PageProps<"/labels/[setId]">;

export const metadata: Metadata = { title: "Drug label" };

export default function LabelPage(props: Props) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <Suspense fallback={<p className="text-lg text-muted">Loading…</p>}>
        <Label {...props} />
      </Suspense>
    </main>
  );
}

async function Label({ params, searchParams }: Props) {
  const { setId } = await params;
  const { version } = await searchParams;
  const label = await getLabel(
    setId,
    version === undefined ? undefined : Number(version),
  );
  if (!label) notFound();

  const [sections, versions] = await Promise.all([
    getSections(setId, label.version),
    getVersions(setId),
  ]);
  if (!sections || !versions?.[0]) notFound();
  const newest = versions[0].version;

  return (
    <>
      <h1 className="max-w-[18ch] text-5xl font-extrabold tracking-[-0.045em] [overflow-wrap:anywhere] sm:text-7xl">
        {label.title}
      </h1>
      <p className="mt-4 mb-3 text-xl sm:text-2xl">{label.manufacturer}</p>
      <CategoryBadge category={label.category} />
      <div className="mt-2 max-w-3xl text-lg text-muted">
        {describeProducts(label.products).map((line) => (
          <p key={line}>{line}</p>
        ))}
      </div>

      <div className="mt-7 flex flex-wrap items-center gap-3">
        <nav aria-label="Label versions" className="max-sm:w-full">
          <ul className="flex flex-wrap gap-1 rounded-3xl bg-soft p-1 max-sm:flex-col">
            {versions.map((item) => (
              <li key={item.version}>
                <Link
                  href={
                    item.version === newest
                      ? `/labels/${setId}`
                      : `/labels/${setId}?version=${item.version}`
                  }
                  aria-current={item.version === label.version || undefined}
                  className="block rounded-full px-5 py-2.5 font-semibold text-muted hover:text-ink aria-[current]:bg-page aria-[current]:text-ink aria-[current]:shadow-sm"
                >
                  Version {item.version}{" "}
                  <span className="font-normal whitespace-nowrap">
                    {formatDate(item.effective_date)}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <a
          href={label.source_url}
          className="rounded-full bg-accent px-6 py-3.5 font-semibold text-on-accent transition-transform hover:scale-[1.03] active:scale-[0.98]"
        >
          Read the original on DailyMed
        </a>
        {versions.length > 1 && (
          <Link
            href={`/labels/${setId}/changes`}
            className="rounded-full px-6 py-3.5 font-semibold text-accent ring-1 ring-line hover:ring-accent"
          >
            See what changed
          </Link>
        )}
        <Link
          href={`/compare?a=${setId}`}
          className="rounded-full px-6 py-3.5 font-semibold text-accent ring-1 ring-line hover:ring-accent"
        >
          Compare with another label
        </Link>
      </div>
      {label.version < newest && (
        <p className="mt-4 max-w-prose text-lg font-semibold text-problem">
          This is an older version. The information may have changed in version{" "}
          {newest}.
        </p>
      )}

      <section className="mt-10">
        <h2 className="mb-3 text-2xl font-extrabold tracking-[-0.02em]">
          Where to get it
        </h2>
        <WhereToGet
          category={label.category}
          title={label.title}
          manufacturer={label.manufacturer}
        />
        <div className="mt-6">
          <NearbyStores pharmacies={label.category === "prescription"} />
        </div>
      </section>

      <LabelSections sections={sections.items} />
    </>
  );
}
