import Link from "next/link";

/** A share from 0 to 1 as a thin bar, with the number beside it in text. */
export function Share({
  value,
  label,
}: {
  value: number | null;
  label: string;
}) {
  if (value === null) return <span className="text-muted">Not measured</span>;
  const shown = `${Math.round(value * 100)}%`;
  return (
    <span className="flex min-w-36 items-center gap-3">
      <span className="w-10 shrink-0 text-right tabular-nums">{shown}</span>
      <span
        role="meter"
        aria-label={label}
        aria-valuenow={Math.round(value * 100)}
        aria-valuemin={0}
        aria-valuemax={100}
        className="h-1.5 flex-1 overflow-hidden rounded-full bg-line"
      >
        <span
          className="block h-full rounded-full bg-accent"
          style={{ width: shown }}
        />
      </span>
    </span>
  );
}

/** One of a set of links that changes what a section shows. */
export function Choice({
  href,
  current,
  children,
}: {
  href: string;
  current: boolean;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={href}
      scroll={false}
      aria-current={current ? "true" : undefined}
      className="rounded-full px-5 py-2.5 font-semibold whitespace-nowrap text-muted hover:text-ink aria-[current]:bg-page aria-[current]:text-ink aria-[current]:shadow-sm"
    >
      {children}
    </Link>
  );
}

export function Choices({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <nav aria-label={label} className="max-w-full">
      <div className="flex w-fit max-w-full gap-1 overflow-x-auto rounded-full bg-soft p-1">
        {children}
      </div>
    </nav>
  );
}

/** A table that scrolls sideways on its own on small screens, never the page. */
export function Table({
  caption,
  head,
  children,
}: {
  caption: string;
  head: string[];
  children: React.ReactNode;
}) {
  return (
    <div className="mt-6 overflow-x-auto rounded-3xl ring-1 ring-line">
      <table className="w-full min-w-[44rem] text-left">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-soft text-sm text-muted">
          <tr>
            {head.map((name) => (
              <th key={name} scope="col" className="px-5 py-3 font-semibold">
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line tabular-nums">{children}</tbody>
      </table>
    </div>
  );
}

export const cell = "px-5 py-3.5 align-middle";
