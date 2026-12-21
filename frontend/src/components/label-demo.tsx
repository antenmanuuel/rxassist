"use client";

import { useState } from "react";

import { exampleLabel, examples, type Example } from "@/content/example-label";
import { topicColor } from "@/lib/topics";

export function LabelDemo() {
  const [active, setActive] = useState<Example>(examples[0]);

  return (
    <div className="grid gap-3 lg:grid-cols-[22rem_1fr] lg:gap-4">
      <ul className="grid grid-cols-2 gap-3 lg:grid-cols-1 lg:gap-4">
        {examples.map((example) => (
          <li key={example.id}>
            <button
              type="button"
              aria-pressed={example.id === active.id}
              aria-controls="label-passage"
              onClick={() => setActive(example)}
              className={`${topicColor[example.topic]} flex h-full min-h-28 w-full cursor-pointer items-end rounded-3xl p-5 text-left text-lg leading-tight font-bold tracking-[-0.01em] text-topic-ink ring-topic-ink transition duration-200 hover:-translate-y-0.5 active:scale-[0.98] aria-pressed:ring-3 sm:text-xl lg:p-6 lg:text-2xl`}
            >
              {example.question}
            </button>
          </li>
        ))}
      </ul>

      <div className="flex flex-col overflow-hidden rounded-3xl bg-page">
        <div className="border-b border-line px-6 py-5 sm:px-9">
          <p className="text-lg font-bold">{exampleLabel.product}</p>
          <p className="text-muted">
            {exampleLabel.manufacturer} Version {exampleLabel.version},
            effective {exampleLabel.effectiveDate}.
          </p>
        </div>

        <div className="grid flex-1 md:grid-cols-[1fr_16rem]">
          <div
            id="label-passage"
            aria-live="polite"
            className="flex min-h-[27rem] flex-col px-6 py-7 sm:px-9 md:min-h-0"
          >
            <Passage key={active.id} example={active} />
            <p className="mt-auto pt-8 text-muted">
              Quoted from the published label.{" "}
              <a
                href={exampleLabel.url}
                className="font-semibold text-accent hover:underline"
              >
                Read it on DailyMed
              </a>
            </p>
          </div>
          <ol
            aria-label="Sections in this label"
            className="hidden py-6 pr-6 text-[0.9375rem] text-muted md:block"
          >
            {exampleLabel.sections.map(([number, title]) => {
              const isCurrent = number === active.section;
              return (
                <li
                  key={number}
                  aria-current={isCurrent || undefined}
                  className={`grid grid-cols-[1.75rem_1fr] rounded-lg px-3 py-1 leading-snug ${
                    isCurrent
                      ? `${topicColor[active.topic]} font-semibold text-topic-ink`
                      : ""
                  }`}
                >
                  <span className="tabular-nums">{number}</span>
                  {title}
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </div>
  );
}

function Passage({ example }: { example: Example }) {
  const { topic, heading, lead, highlight, rest } = example;
  return (
    <div
      style={{ "--mark": `var(--topic-${topic})` } as React.CSSProperties}
      className="sheet-in max-w-[36rem] font-source text-lg leading-[1.7] sm:text-xl sm:leading-[1.7]"
    >
      <h3 className="font-semibold">{heading}</h3>
      {lead && <p className="mt-3">{lead}</p>}
      {highlight.length === 1 ? (
        <p className="mt-3">
          <mark className="passage-mark">{highlight[0]}</mark>
        </p>
      ) : (
        <ul className="mt-3 list-disc space-y-2 pl-5">
          {highlight.map((item) => (
            <li key={item}>
              <mark className="passage-mark">{item}</mark>
            </li>
          ))}
        </ul>
      )}
      {rest && <p className="mt-3">{rest}</p>}
    </div>
  );
}
