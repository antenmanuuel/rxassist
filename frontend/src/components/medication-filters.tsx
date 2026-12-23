"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId } from "react";

import type { MedicationFilters as Filters } from "@/lib/labels";
import {
  formName,
  kindName,
  readFilters,
  toQuery,
} from "@/lib/medication-filters";

import { categoryName } from "./category-badge";

export function MedicationFilters({
  hash,
  filters,
  manufacturers,
}: {
  /** The text someone searched for, as "#…". It stays out of what a server receives. */
  hash: string;
  filters: Filters;
  manufacturers: { name: string; label_count: number }[];
}) {
  const router = useRouter();
  const address = (query: Record<string, string>) => {
    const text = new URLSearchParams(query).toString();
    return `/medications${text && `?${text}`}${hash}`;
  };

  function apply(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const chosen = new FormData(event.currentTarget);
    router.push(
      address(
        toQuery(
          readFilters(Object.fromEntries(chosen) as Record<string, string>),
        ),
      ),
    );
  }

  const narrowed = filters.kind || filters.form || filters.manufacturer;
  return (
    <>
      <nav aria-label="Type of medication" className="mt-8">
        <ul className="flex w-fit flex-wrap gap-1 rounded-3xl bg-soft p-1">
          {([undefined, "otc", "prescription"] as const).map((option) => (
            <li key={option ?? "all"}>
              <Link
                href={address(toQuery({ ...filters, category: option }))}
                aria-current={option === filters.category || undefined}
                className="block rounded-full px-4 py-2.5 font-semibold text-muted hover:text-ink aria-[current]:bg-page aria-[current]:text-ink aria-[current]:shadow-sm sm:px-5"
              >
                {option ? categoryName[option] : "All"}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      <form
        // A new address starts the menus over, so they always show what is applied.
        key={JSON.stringify(filters)}
        action="/medications"
        onSubmit={apply}
        aria-label="Filter medications"
        className="mt-5 flex flex-wrap items-end gap-3"
      >
        {filters.category && (
          <input type="hidden" name="type" value={filters.category} />
        )}
        <Menu
          label="Brand or generic"
          name="kind"
          value={filters.kind}
          options={Object.entries(kindName)}
        />
        <Menu
          label="Form"
          name="form"
          value={filters.form}
          options={Object.entries(formName)}
        />
        <Menu
          label="Manufacturer"
          name="manufacturer"
          value={filters.manufacturer}
          options={manufacturers.map(({ name, label_count }) => [
            name,
            `${name} (${label_count})`,
          ])}
        />
        <button
          type="submit"
          className="h-12 cursor-pointer rounded-full bg-accent px-6 font-semibold text-on-accent transition-transform hover:scale-[1.03] active:scale-[0.98]"
        >
          Apply
        </button>
        {narrowed && (
          <Link
            href={address(toQuery({ category: filters.category }))}
            className="flex h-12 items-center px-3 font-semibold text-accent hover:underline"
          >
            Clear filters
          </Link>
        )}
      </form>
      <p className="mt-4 max-w-prose text-sm text-muted">
        Labels don’t say whether a product is a brand. Here, a store brand is
        sold by CVS, Walgreens or Walmart, and a generic is sold under the name
        of its ingredient.
      </p>
    </>
  );
}

function Menu({
  label,
  name,
  value,
  options,
}: {
  label: string;
  name: string;
  value?: string | null;
  options: [string, string][];
}) {
  const id = useId();
  return (
    <div className="flex min-w-0 flex-col gap-1 max-sm:w-full">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      <select
        id={id}
        name={name}
        defaultValue={value ?? ""}
        className="h-12 w-full cursor-pointer rounded-full bg-field px-5 ring-1 ring-field-line sm:max-w-64"
      >
        <option value="">Any</option>
        {options.map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}
