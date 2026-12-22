import Link from "next/link";

import { formatDate } from "@/lib/format";
import type { LabelDetail, Section } from "@/lib/labels";
import {
  findTopics,
  topicColor,
  topicSections,
  topics,
  type TopicId,
} from "@/lib/topics";

import { CategoryBadge } from "./category-badge";
import { SectionText } from "./section-text";

export type Compared = { label: LabelDetail; sections: Section[] };

/** Topics in the usual order, with the labels that cover each one. */
export function coverage(compared: Compared[]) {
  const covered = compared.map(
    ({ sections }) => new Set(findTopics(sections).map(({ id }) => id)),
  );
  return topics
    .map((topic) => ({
      ...topic,
      in: compared.filter((_, index) => covered[index].has(topic.id)),
    }))
    .filter((topic) => topic.in.length > 0);
}

/** The topic to show first: the one asked for, else the first that every label covers. */
export function chooseTopic(compared: Compared[], asked?: string): TopicId {
  const found = coverage(compared);
  return (
    found.find((topic) => topic.id === asked) ??
    found.find((topic) => topic.in.length === compared.length) ??
    found[0] ??
    topics[0]
  ).id;
}

export function LabelComparison({
  compared,
  topic,
  topicHref,
}: {
  compared: Compared[];
  topic: TopicId;
  /** The address of the comparison, with the topic to be added at the end. */
  topicHref: string;
}) {
  const found = coverage(compared);
  const question = topics.find((item) => item.id === topic)?.question;

  return (
    <>
      <nav aria-label="Topics" className="mt-12">
        <ul
          // One row to swipe on phones, so that the labels stay close to the top.
          className="-mx-5 flex gap-2 overflow-x-auto px-5 pb-2 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0"
        >
          {found.map((item) => {
            const current = item.id === topic;
            const only = item.in.length < compared.length ? item.in[0] : null;
            return (
              <li key={item.id} className="shrink-0 sm:shrink">
                <Link
                  href={`${topicHref}${item.id}`}
                  aria-current={current ? "true" : undefined}
                  scroll={false}
                  className={`block rounded-2xl px-4 py-2.5 leading-tight font-semibold transition active:scale-[0.98] ${
                    current
                      ? `${topicColor[item.id]} text-topic-ink`
                      : "bg-soft hover:bg-line"
                  }`}
                >
                  {item.question}
                  {only && (
                    <span className="block text-sm font-medium opacity-80">
                      Only in {only.label.title}
                    </span>
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <p className="mt-6 max-w-prose text-muted">
        Each column is copied from its label as published. RxAssist does not say
        which product is better, or which one is right for anyone.
      </p>

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        {compared.map(({ label, sections }, index) => {
          const shown = topicSections(sections, topic);
          const headingId = `compared-${index}`;
          return (
            <section
              key={`${label.set_id}-${index}`}
              aria-labelledby={headingId}
              className="min-w-0 rounded-3xl p-6 ring-1 ring-line sm:p-8"
            >
              <h2
                id={headingId}
                className="text-2xl font-extrabold tracking-[-0.02em] [overflow-wrap:anywhere]"
              >
                {label.title}
              </h2>
              <p className="mt-1 text-muted">
                {label.manufacturer}, version {label.version},{" "}
                {formatDate(label.effective_date)}
              </p>

              {shown.length === 0 ? (
                <p className="mt-6 text-lg">
                  This label has no section on “{question}”
                  {label.category === "otc" &&
                    ". Drug Facts on products sold without a prescription are shorter than prescribing information"}
                  .
                </p>
              ) : (
                <div className="mt-6 font-source">
                  {shown.map((section) => {
                    const heading = [section.number, section.title]
                      .filter(Boolean)
                      .join(" ");
                    return (
                      <div key={section.position} className="not-first:mt-6">
                        {heading && (
                          <h3 className="font-sans text-lg font-semibold [overflow-wrap:anywhere]">
                            {heading}
                          </h3>
                        )}
                        <SectionText text={section.text} />
                      </div>
                    );
                  })}
                  <Link
                    href={`/labels/${label.set_id}?version=${label.version}#section-${shown[0].position}`}
                    className="mt-6 inline-block font-sans font-semibold text-accent hover:underline"
                  >
                    See it in the full label
                  </Link>
                </div>
              )}
            </section>
          );
        })}
      </div>
    </>
  );
}

/** A chosen label, with a way to choose another. */
export function ChosenLabel({
  label,
  changeHref,
}: {
  label: LabelDetail;
  changeHref: string;
}) {
  return (
    <div className="flex h-full flex-col items-start rounded-3xl bg-soft p-6">
      <CategoryBadge category={label.category} />
      <p className="mt-3 text-2xl font-extrabold tracking-[-0.02em] [overflow-wrap:anywhere]">
        {label.title}
      </p>
      <p className="mt-1 text-muted">{label.manufacturer}</p>
      <div className="mt-auto flex gap-5 pt-4 font-semibold">
        <Link
          href={`/labels/${label.set_id}`}
          className="text-accent hover:underline"
        >
          Read the label
        </Link>
        <Link href={changeHref} className="text-accent hover:underline">
          Choose another
        </Link>
      </div>
    </div>
  );
}
