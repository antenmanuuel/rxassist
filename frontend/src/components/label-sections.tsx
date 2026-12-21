import type { Section } from "@/lib/labels";
import { toBlocks } from "@/lib/section-text";
import { findTopics, topicColor } from "@/lib/topics";

import { SectionNav, type SectionLink } from "./section-nav";

const BOXED_WARNING = "34066-1";
const PACKAGE_LABEL = "51945-4";

const anchor = (position: number) => `section-${position}`;

export function LabelSections({ sections }: { sections: Section[] }) {
  const found = findTopics(sections);
  const topicAt = new Map(found.map((topic) => [topic.position, topic]));

  return (
    <>
      {found.length > 0 && (
        <nav aria-label="Common questions" className="mt-14">
          <h2 className="text-3xl font-extrabold tracking-[-0.03em] sm:text-4xl">
            What do you want to know?
          </h2>
          <ul className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
            {found.map(({ id, question, position }) => (
              <li key={id}>
                <a
                  href={`#${anchor(position)}`}
                  className={`${topicColor[id]} flex h-full min-h-28 items-end rounded-3xl p-5 text-lg leading-tight font-bold tracking-[-0.01em] text-topic-ink transition duration-200 hover:-translate-y-0.5 active:scale-[0.98] sm:min-h-36 sm:p-6 sm:text-2xl`}
                >
                  {question}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      )}

      <div className="mt-14 gap-10 lg:grid lg:grid-cols-[17rem_minmax(0,1fr)]">
        <SectionNav links={toLinks(sections)} />

        <div className="max-lg:mt-6">
          <p className="mb-6 max-w-prose text-muted">
            The text below is copied from the label. Images are left out and
            tables are simplified, so check the original before relying on a
            table.
          </p>
          <article className="font-source">
            {sections.map((section) => {
              const topic = topicAt.get(section.position);
              const isBoxed = section.loinc_code === BOXED_WARNING;
              const Heading = section.depth === 0 ? "h2" : "h3";
              const heading = [section.number, section.title]
                .filter(Boolean)
                .join(" ");
              return (
                <section
                  key={section.position}
                  id={anchor(section.position)}
                  className={
                    isBoxed
                      ? // Printed labels put this warning in a black box too.
                        "my-8 max-w-[48rem] border-4 border-ink p-5 sm:p-8"
                      : section.depth === 0
                        ? "max-w-[48rem] border-t border-line pt-9 pb-2 not-first:mt-9 first:border-t-0 first:pt-0"
                        : "mt-7 max-w-[48rem]"
                  }
                >
                  {topic && (
                    <p
                      className={`${topicColor[topic.id]} mb-3 inline-block rounded-full px-4 py-1.5 font-sans font-bold text-topic-ink`}
                    >
                      {topic.question}
                    </p>
                  )}
                  {heading && (
                    <Heading
                      className={`leading-snug font-semibold [overflow-wrap:anywhere] ${
                        section.depth === 0 ? "text-2xl sm:text-3xl" : "text-xl"
                      }`}
                    >
                      {heading}
                    </Heading>
                  )}
                  <SectionText text={section.text} />
                </section>
              );
            })}
          </article>
        </div>
      </div>
    </>
  );
}

function SectionText({ text }: { text: string }) {
  if (!text) return null;
  return toBlocks(text).map((block, index) =>
    block.kind === "text" ? (
      <p
        key={index}
        className="mt-3.5 text-lg leading-[1.7] [overflow-wrap:anywhere] whitespace-pre-line"
      >
        {block.text}
      </p>
    ) : (
      <Table key={index} rows={block.rows} />
    ),
  );
}

function Table({ rows }: { rows: string[][] }) {
  const width = Math.max(...rows.map((row) => row.length));
  return (
    <div
      role="region"
      aria-label="Table from the label"
      // Lets keyboard users scroll a wide table.
      tabIndex={0}
      className="mt-5 overflow-x-auto rounded-2xl ring-1 ring-line"
    >
      <table className="w-full text-left leading-normal">
        <tbody className="divide-y divide-line">
          {rows.map((row, index) => (
            <tr key={index} className={row.length < width ? "bg-soft" : ""}>
              {row.map((cell, column) => (
                <td
                  key={column}
                  colSpan={row.length < width ? width : undefined}
                  className="min-w-28 px-4 py-2.5 align-top"
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Lists the main sections. Pictures of packages share one link, as there can be many. */
function toLinks(sections: Section[]): SectionLink[] {
  const main = sections.filter((section) => section.depth === 0);
  const packages = main.filter((item) => item.loinc_code === PACKAGE_LABEL);
  return main
    .filter((item) => !packages.includes(item) || item === packages[0])
    .map((item) => ({
      id: anchor(item.position),
      number: item.number,
      title:
        item === packages[0]
          ? "Package labels"
          : sentenceCase(item.title ?? "Untitled section"),
    }));
}

/** Makes capital titles easier to scan. The label text itself is never changed. */
function sentenceCase(title: string): string {
  if (title !== title.toUpperCase()) return title;
  const lower = title.toLowerCase().replace(/\b(spl|usp)\b/g, (word) => {
    return word.toUpperCase();
  });
  return lower.charAt(0).toUpperCase() + lower.slice(1);
}
