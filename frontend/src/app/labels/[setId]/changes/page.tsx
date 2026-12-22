import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { ChangeList } from "@/components/label-changes";
import { formatDate } from "@/lib/format";
import { compareSections } from "@/lib/diff";
import { getLabel, getSections, getVersions } from "@/lib/labels";

export const metadata: Metadata = { title: "What changed in a label" };

type Props = PageProps<"/labels/[setId]/changes">;

export default function ChangesPage(props: Props) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <Suspense fallback={<p className="text-lg text-muted">Loading…</p>}>
        <Changes {...props} />
      </Suspense>
    </main>
  );
}

async function Changes({ params, searchParams }: Props) {
  const { setId } = await params;
  const asked = await searchParams;
  const versions = await getVersions(setId);
  if (!versions?.length) notFound();
  const numbers = versions.map((item) => item.version);
  const pick = (key: string, fallback: number) => {
    const value = Number(asked[key]);
    return numbers.includes(value) ? value : fallback;
  };
  const to = pick("to", numbers[0]);
  const from = pick("from", numbers.find((n) => n < to) ?? to);

  const [label, before, after] = await Promise.all([
    getLabel(setId, to),
    getSections(setId, from),
    getSections(setId, to),
  ]);
  if (!label || !before || !after) notFound();
  const changes = from === to ? [] : compareSections(before.items, after.items);
  const count = (status: string) =>
    changes.filter((change) => change.status === status).length;
  const dateOf = (version: number) =>
    formatDate(
      versions.find((item) => item.version === version)!.effective_date,
    );

  return (
    <>
      <Link
        href={`/labels/${setId}`}
        className="font-semibold text-accent hover:underline"
      >
        Back to the label
      </Link>
      <h1 className="mt-4 max-w-[20ch] text-5xl font-extrabold tracking-[-0.045em] [overflow-wrap:anywhere] sm:text-7xl">
        What changed in {label.title}
      </h1>
      <p className="mt-4 text-xl">{label.manufacturer}</p>

      {versions.length < 2 ? (
        <p className="mt-10 max-w-prose text-lg">
          Only one version of this label is stored, so there is nothing to
          compare yet. A new version is kept when the manufacturer publishes
          one.
        </p>
      ) : (
        <>
          <form className="mt-8 flex flex-wrap items-end gap-3">
            {(
              [
                ["from", "From version", from],
                ["to", "To version", to],
              ] as const
            ).map(([name, text, value]) => (
              <label key={name} className="flex flex-col gap-1 font-semibold">
                {text}
                <select
                  name={name}
                  defaultValue={value}
                  className="h-12 rounded-full bg-field px-5 font-normal ring-1 ring-field-line"
                >
                  {versions.map((item) => (
                    <option key={item.version} value={item.version}>
                      Version {item.version}, {formatDate(item.effective_date)}
                    </option>
                  ))}
                </select>
              </label>
            ))}
            <button
              type="submit"
              className="h-12 cursor-pointer rounded-full bg-accent px-6 font-semibold text-on-accent"
            >
              Compare
            </button>
          </form>

          {from === to ? (
            <p className="mt-10 text-lg">Choose two different versions.</p>
          ) : (
            <>
              <p className="mt-10 max-w-3xl text-2xl font-bold tracking-[-0.02em]">
                From version {from} ({dateOf(from)}) to version {to} (
                {dateOf(to)})
                {count("same") === changes.length
                  ? ": the text did not change."
                  : `: ${count("changed")} sections changed, ${count("added")} added and ${count("removed")} removed. ${count("same")} did not change.`}
              </p>
              {count("same") === changes.length ? (
                <p className="mt-3 max-w-prose text-lg">
                  The text is the same in both versions. Manufacturers also
                  publish a new version for changes outside the text, such as
                  product codes, packaging or pictures, which are not compared
                  here.
                </p>
              ) : (
                <>
                  <p className="mt-3 max-w-prose text-muted">
                    Words are compared in the text copied from each version.
                    Removed words are{" "}
                    <del className="bg-removed px-0.5">struck through</del> and
                    new words are{" "}
                    <ins className="bg-added px-0.5">underlined</ins>. Images
                    and table layout are not compared.
                  </p>
                  <ChangeList changes={changes} setId={setId} to={to} />
                </>
              )}
            </>
          )}
        </>
      )}
    </>
  );
}
