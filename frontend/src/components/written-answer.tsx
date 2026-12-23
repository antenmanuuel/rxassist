"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import {
  type Answer,
  type FailureReason,
  readEvents,
  type Source,
  sourcePath,
  type Stage,
  type Statement,
  toPlainText,
} from "@/lib/answers";
import { nameIngredients } from "@/lib/format";
import type { Writer } from "@/lib/writer";

import { WriterText } from "./writer-text";

const stages: { value: Stage; name: string }[] = [
  { value: "searching", name: "Finding the passages" },
  { value: "writing", name: "Writing from them" },
  { value: "checking", name: "Checking every quote" },
];

/** "too_many" comes from the limit for each visitor, before the question reaches the API. */
export type Failure = FailureReason | "too_many";

export const failures: Record<Failure, string> = {
  too_many: "You’ve asked several questions in a short time.",
  search_unavailable: "The labels can’t be searched right now.",
  model_unavailable: "The writing service can’t be reached right now.",
  spending_limit: "This month’s budget for written answers is used up.",
  refused: "The writing service declined this question.",
  unusable: "The answer arrived incomplete, so it isn’t shown.",
};

export function WrittenBy({ writer }: { writer: Promise<Writer | null> }) {
  return (
    <WriterText writer={writer}>
      {(known) =>
        known ? `Written by ${known.assistant}, an AI.` : "Written by an AI."
      }
    </WriterText>
  );
}

type State =
  | { step: "idle" }
  | { step: "working"; stage: Stage }
  | { step: "done"; answer: Answer }
  | { step: "failed"; reason: Failure };

/** Writes an answer only when asked, because each one costs money. */
export function WrittenAnswer({
  question,
  matchMedication,
  writer,
}: {
  question: string;
  matchMedication: boolean;
  writer: Promise<Writer | null>;
}) {
  const [state, setState] = useState<State>({ step: "idle" });
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function write() {
    const controller = new AbortController();
    request.current = controller;
    setState({ step: "working", stage: "searching" });
    let last: State = { step: "failed", reason: "model_unavailable" };
    try {
      const response = await fetch("/api/answers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, matchMedication }),
        signal: controller.signal,
      });
      if (response.ok && response.body) {
        for await (const event of readEvents(response.body)) {
          if (event.type === "progress") {
            setState({ step: "working", stage: event.stage });
          } else if (event.type === "answer") {
            last = { step: "done", answer: event };
          } else {
            last = { step: "failed", reason: event.reason };
          }
        }
      } else if (response.status === 429) {
        last = { step: "failed", reason: "too_many" };
      }
    } catch {
      // Shown as a failure below, unless the reader stopped it.
    }
    if (controller.signal.aborted) return;
    setState(last);
  }

  function stop() {
    request.current?.abort();
    setState({ step: "idle" });
  }

  return (
    <section
      aria-label="Written answer"
      className="mt-10 rounded-[2rem] bg-tint p-6 sm:p-10"
    >
      {state.step === "idle" && (
        <div className="flex flex-wrap items-center justify-between gap-x-10 gap-y-5">
          <div>
            <h2 className="text-2xl font-extrabold tracking-[-0.02em] sm:text-3xl">
              <WriterText writer={writer}>
                {(known) => `Have ${known?.assistant ?? "an AI"} explain it`}
              </WriterText>
            </h2>
            <p className="mt-2 max-w-xl text-lg text-muted">
              It reads these labels, answers in plain words, and shows the label
              text behind every sentence.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button onClick={write}>Write an answer</Button>
          </div>
        </div>
      )}
      <div aria-live="polite">
        {state.step === "working" && <Progress stage={state.stage} />}
        {state.step === "done" && (
          <Result answer={state.answer} writer={writer} />
        )}
        {state.step === "failed" && (
          <p className="text-xl font-semibold">
            {failures[state.reason]}{" "}
            <span className="font-normal">
              The passages below still come straight from the labels.
            </span>
          </p>
        )}
      </div>
      {state.step === "working" && (
        <div className="mt-7">
          <Button onClick={stop} quiet>
            Stop
          </Button>
        </div>
      )}
      {state.step === "failed" && state.reason !== "spending_limit" && (
        <div className="mt-6">
          <Button onClick={write}>Try again</Button>
        </div>
      )}
    </section>
  );
}

export function Button({
  onClick,
  quiet = false,
  children,
}: {
  onClick: () => void;
  quiet?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`cursor-pointer rounded-full px-6 py-3 font-semibold active:scale-[0.98] ${quiet ? "bg-page text-ink" : "bg-accent text-on-accent"}`}
    >
      {children}
    </button>
  );
}

function Progress({ stage }: { stage: Stage }) {
  const current = stages.findIndex(({ value }) => value === stage);
  return (
    <ol className="space-y-2 text-2xl font-extrabold tracking-[-0.02em] sm:text-3xl">
      {stages.map(({ value, name }, index) => (
        <li
          key={value}
          aria-current={index === current ? "step" : undefined}
          className={
            index === current ? "motion-safe:animate-pulse" : "text-muted/60"
          }
        >
          {name}
          {index < current && <span className="sr-only"> (done)</span>}
        </li>
      ))}
    </ol>
  );
}

function Result({
  answer,
  writer,
}: {
  answer: Answer;
  writer: Promise<Writer | null>;
}) {
  if (answer.decision === "personal_advice") {
    return (
      <Message title="This one is for your doctor or pharmacist">
        It asks what to do in a personal situation, and a label can’t answer
        that. The passages below show what the labels say in general.
      </Message>
    );
  }
  if (answer.decision === "which_medicine") {
    return (
      <Message title="Which medicine?">
        The amount is different for each one. Add the name from the package.
      </Message>
    );
  }
  if (answer.decision === "not_in_labels") {
    return (
      <Message title="The labels here don’t answer that">
        {answer.removed > 0
          ? "An answer was written, but its quotes could not be found in the labels, so it isn’t shown."
          : "Nothing found in them settles the question, so there is no answer to show."}
      </Message>
    );
  }
  return (
    <>
      <ol className="max-w-3xl space-y-6">
        {answer.statements.map((statement, index) => (
          <li key={index}>
            <CitedStatement statement={statement} sources={answer.sources} />
          </li>
        ))}
      </ol>
      <Notices answer={answer} />
      <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-4 border-t border-ink/10 pt-6">
        <CopyButton answer={answer} />
        <p className="max-w-2xl flex-1 basis-72 text-muted">
          <WrittenBy writer={writer} /> Each quote was found in the label, but
          the wording around it can still be wrong. Not medical advice.
        </p>
      </div>
    </>
  );
}

export function Message({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <>
      <h2 className="text-2xl font-extrabold tracking-[-0.02em] sm:text-3xl">
        {title}
      </h2>
      <p className="mt-2 max-w-2xl text-lg text-muted">{children}</p>
    </>
  );
}

export function CitedStatement({
  statement,
  sources,
}: {
  statement: Statement;
  sources: Source[];
}) {
  const [open, setOpen] = useState<number | null>(null);
  const numbers = [...new Set(statement.citations.map(({ source }) => source))];
  const source = sources.find(({ number }) => number === open);
  const about = statement.ingredients.length
    ? sources.find(({ number }) => number === numbers[0])
    : undefined;
  return (
    <>
      {about && (
        <h3 className="mb-1 text-xl font-extrabold tracking-[-0.02em] sm:text-2xl">
          {nameIngredients(statement.ingredients)}{" "}
          <span className="text-lg font-normal tracking-normal text-muted">
            {statement.brand
              ? `such as ${statement.brand}. From the ${about.label_title} label`
              : `${about.label_title} label`}
          </span>
        </h3>
      )}
      <p
        className={
          about
            ? "text-lg leading-relaxed sm:text-xl sm:leading-relaxed"
            : "text-xl leading-relaxed font-medium sm:text-2xl sm:leading-relaxed"
        }
      >
        {statement.text}{" "}
        {numbers.map((number) => (
          <button
            key={number}
            type="button"
            aria-expanded={open === number}
            aria-label={`Source ${number}`}
            onClick={() => setOpen(open === number ? null : number)}
            className="mr-1.5 inline-grid size-8 cursor-pointer place-items-center rounded-full bg-page align-middle text-base font-bold text-accent select-none hover:bg-accent hover:text-on-accent aria-expanded:bg-accent aria-expanded:text-on-accent"
          >
            {number}
          </button>
        ))}
      </p>
      {source && (
        <div className="mt-4 rounded-2xl bg-page p-5 sm:p-6">
          {statement.citations
            .filter((citation) => citation.source === open)
            .map((citation) => (
              <blockquote
                key={citation.start_offset}
                className="mb-3 font-source text-lg leading-[1.8] [overflow-wrap:anywhere]"
              >
                <mark className="bg-topic-warnings box-decoration-clone px-1 py-0.5 text-topic-ink">
                  {citation.quote}
                </mark>
              </blockquote>
            ))}
          <p className="font-semibold">
            {source.label_title}{" "}
            <span className="font-normal text-muted">
              {source.manufacturer}
            </span>
          </p>
          {source.headings && <p className="text-muted">{source.headings}</p>}
          <Link
            href={sourcePath(source)}
            className="mt-2 inline-block font-semibold text-accent hover:underline"
          >
            Read this section in the label
          </Link>
        </div>
      )}
    </>
  );
}

export function Notices({ answer }: { answer: Answer }) {
  const byProduct = answer.statements.some(
    ({ ingredients }) => ingredients.length > 0,
  );
  const notices = [
    !answer.fully_answered &&
      (byProduct
        ? "This answer leaves out some of the products or a part of the question."
        : "The labels found here cover only part of the question."),
    byProduct &&
      "These are not all the warnings. Read the whole label before you use a product.",
    answer.removed === 1 &&
      "One sentence was left out because it failed the check against the labels.",
    answer.removed > 1 &&
      `${answer.removed} sentences were left out because they failed the check against the labels.`,
    !answer.complete &&
      "Part of the search is unavailable right now, so something may be missing.",
  ].filter((notice) => typeof notice === "string");
  if (notices.length === 0) return null;
  return (
    <ul className="mt-7 max-w-3xl space-y-1 text-lg font-semibold">
      {notices.map((notice) => (
        <li key={notice}>{notice}</li>
      ))}
    </ul>
  );
}

export function CopyButton({ answer }: { answer: Answer }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(
        toPlainText(answer, window.location.origin),
      );
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }
  return (
    <Button onClick={copy} quiet>
      {copied ? "Copied" : "Copy with sources"}
    </Button>
  );
}
