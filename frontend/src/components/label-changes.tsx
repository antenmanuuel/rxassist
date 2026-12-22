import Link from "next/link";

import { type Change, type Part, trimSame } from "@/lib/diff";

import { SectionText } from "./section-text";

const order = ["changed", "added", "removed"] as const;
const titles = {
  changed: "Changed sections",
  added: "New sections",
  removed: "Removed sections",
};

export function ChangeList({
  changes,
  setId,
  to,
}: {
  changes: Change[];
  setId: string;
  to: number;
}) {
  const same = changes.filter((change) => change.status === "same");
  return (
    <div className="mt-10 max-w-[52rem]">
      {order.map((status) => {
        const items = changes.filter((change) => change.status === status);
        if (items.length === 0) return null;
        return (
          <section
            key={status}
            aria-labelledby={`changes-${status}`}
            className="mt-12"
          >
            <h2
              id={`changes-${status}`}
              className="text-3xl font-extrabold tracking-[-0.03em]"
            >
              {titles[status]}{" "}
              <span className="font-normal text-muted">{items.length}</span>
            </h2>
            <ul className="mt-4 divide-y divide-line border-y border-line">
              {items.map((change, index) => (
                <li key={`${change.heading}-${index}`} className="py-6">
                  <ChangeItem change={change} setId={setId} to={to} />
                </li>
              ))}
            </ul>
          </section>
        );
      })}
      {same.length > 0 && (
        <details className="mt-12">
          <summary className="cursor-pointer text-lg font-semibold">
            {same.length} sections did not change
          </summary>
          <ul className="mt-3 columns-1 gap-8 text-muted sm:columns-2">
            {same.map((change, index) => (
              <li
                key={`${change.heading}-${index}`}
                className="break-inside-avoid py-1"
              >
                {change.heading}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function ChangeItem({
  change,
  setId,
  to,
}: {
  change: Change;
  setId: string;
  to: number;
}) {
  const heading = (
    <h3 className="text-xl font-semibold [overflow-wrap:anywhere]">
      {change.heading}
    </h3>
  );
  if (change.status === "changed") {
    return (
      <>
        <div className="flex flex-wrap items-baseline justify-between gap-x-6">
          {heading}
          <Link
            href={`/labels/${setId}?version=${to}#section-${change.after.position}`}
            className="font-semibold text-accent hover:underline"
          >
            Read it in the label
          </Link>
        </div>
        {change.parts ? (
          <Words parts={trimSame(change.parts)} />
        ) : (
          <>
            <p className="mt-3 text-muted">
              Most of this section was rewritten, so the two versions are shown
              in full.
            </p>
            <Version name="Before" text={change.before.text} />
            <Version name="After" text={change.after.text} />
          </>
        )}
      </>
    );
  }
  if (change.status === "same") return heading;
  const added = change.status === "added";
  return (
    <>
      {heading}
      <Version
        name={added ? "Show the new text" : "Show the removed text"}
        text={added ? change.after.text : change.before.text}
      />
    </>
  );
}

function Words({ parts }: { parts: Part[] }) {
  return (
    <p className="mt-3 font-source text-lg leading-relaxed [overflow-wrap:anywhere] whitespace-pre-line">
      {parts.map((part, index) =>
        part.kind === "removed" ? (
          <del key={index} className="rounded bg-removed px-0.5">
            {part.text}
          </del>
        ) : part.kind === "added" ? (
          <ins key={index} className="rounded bg-added px-0.5">
            {part.text}
          </ins>
        ) : (
          <span key={index}>{part.text}</span>
        ),
      )}
    </p>
  );
}

function Version({ name, text }: { name: string; text: string }) {
  return (
    <details className="mt-3">
      <summary className="cursor-pointer font-semibold text-accent">
        {name}
      </summary>
      <div className="font-source">
        <SectionText text={text} />
      </div>
    </details>
  );
}
