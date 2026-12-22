"use client";

import Link from "next/link";
import { useEffect, useState, useSyncExternalStore } from "react";

import type { Passage, SearchResults } from "@/lib/labels";
import { record } from "@/lib/history";
import { type Method, readQuestion, searchPath } from "@/lib/search";

import { MedicationSearch } from "./medication-search";
import { CategoryBadge } from "./category-badge";
import { SectionText } from "./section-text";
import { SymptomHelp } from "./symptom-help";
import { WrittenAnswer } from "./written-answer";

const examples = [
  {
    question: "Can I drink wine while taking metformin?",
    color: "bg-topic-interactions",
  },
  {
    question: "What happens if I stop sertraline suddenly?",
    color: "bg-topic-warnings",
  },
  {
    question: "What can I buy for a headache?",
    color: "bg-topic-dosing",
  },
  {
    question: "Which foods matter with warfarin?",
    color: "bg-topic-effects",
  },
];

const methods: { value: Method; name: string }[] = [
  { value: "reranked", name: "Best match" },
  { value: "bm25", name: "Exact words" },
];

type Outcome = { key: string; results: SearchResults | null };

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

export function LabelSearch() {
  const hash = useSyncExternalStore(
    subscribe,
    () => window.location.hash,
    () => "",
  );
  const question = readQuestion(hash);
  const [method, setMethod] = useState<Method>("reranked");
  // The question for which the reader asked to search every label.
  const [widened, setWidened] = useState("");
  const matchMedication = widened !== question;
  const [attempt, setAttempt] = useState(0);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const key = `${attempt} ${method} ${matchMedication} ${question}`;

  // Kept only in this browser, and only if the reader turned the history on.
  useEffect(() => record(question), [question]);

  useEffect(() => {
    if (!question) return;
    const controller = new AbortController();
    async function load() {
      let results: SearchResults | null = null;
      try {
        const response = await fetch("/api/search", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, method, matchMedication }),
          signal: controller.signal,
        });
        if (response.ok) results = await response.json();
      } catch {
        // Shown as a failed search below.
      }
      if (!controller.signal.aborted) setOutcome({ key, results });
    }
    void load();
    return () => controller.abort();
  }, [key, question, method, matchMedication]);

  return (
    <>
      <div className="mt-8 max-w-3xl">
        <MedicationSearch key={question} defaultValue={question} asks />
      </div>
      {question ? (
        <SymptomHelp
          key={question}
          question={question}
          assistant={
            <WrittenAnswer
              key={`${matchMedication} ${question}`}
              question={question}
              matchMedication={matchMedication}
            />
          }
        >
          <fieldset className="mt-5 flex w-fit gap-1 rounded-full bg-soft p-1">
            <legend className="sr-only">How to match</legend>
            {methods.map(({ value, name }) => (
              <label
                key={value}
                className="cursor-pointer rounded-full px-5 py-2.5 font-semibold text-muted hover:text-ink has-checked:bg-page has-checked:text-ink has-checked:shadow-sm has-focus-visible:outline-2 has-focus-visible:outline-accent"
              >
                <input
                  type="radio"
                  name="method"
                  value={value}
                  checked={method === value}
                  onChange={() => setMethod(value)}
                  className="sr-only"
                />
                {name}
              </label>
            ))}
          </fieldset>
          <div aria-live="polite" className="mt-12">
            <Results
              outcome={outcome?.key === key ? outcome : null}
              method={method}
              onWiden={() => setWidened(question)}
              onRetry={() => setAttempt(attempt + 1)}
            />
          </div>
        </SymptomHelp>
      ) : (
        <Examples />
      )}
    </>
  );
}

function Examples() {
  return (
    <section className="mt-14">
      <h2 className="text-3xl font-extrabold tracking-[-0.03em] sm:text-4xl">
        Try one of these
      </h2>
      <ul className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {examples.map(({ question, color }) => (
          <li key={question}>
            {/* A plain link, because the router does not announce a changed "#". */}
            <a
              href={searchPath(question)}
              className={`${color} flex h-full min-h-28 items-end rounded-3xl p-5 text-xl leading-tight font-bold tracking-[-0.01em] text-topic-ink transition duration-200 hover:-translate-y-0.5 active:scale-[0.98] sm:min-h-52 sm:p-6 sm:text-2xl`}
            >
              {question}
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Results({
  outcome,
  method,
  onWiden,
  onRetry,
}: {
  outcome: Outcome | null;
  method: Method;
  onWiden: () => void;
  onRetry: () => void;
}) {
  if (!outcome) return <p className="text-lg text-muted">Searching…</p>;
  const { results } = outcome;
  if (!results) {
    return (
      <div className="text-xl">
        <p>The search didn’t work. The rest of the site may still be fine.</p>
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 cursor-pointer rounded-full bg-accent px-6 py-3 text-base font-semibold text-on-accent"
        >
          Search again
        </button>
      </div>
    );
  }
  const limited = results.medications.length > 0 && (
    <Limited medications={results.medications} onWiden={onWiden} />
  );
  if (results.items.length === 0) {
    return (
      <>
        {limited}
        <p className="max-w-2xl text-xl leading-relaxed">
          No label here uses those words.
          {method === "bm25" && " “Best match” may still find something."}
        </p>
      </>
    );
  }
  return (
    <>
      {limited}
      {!results.complete && (
        <p className="mb-4 max-w-3xl text-lg font-semibold">
          Part of the search is unavailable right now, so a good match may be
          missing.
        </p>
      )}
      <p className="max-w-3xl text-lg leading-relaxed text-muted">
        These are the closest passages, best match first. They may not answer
        your question, and only a small set of labels is loaded.
      </p>
      <ol className="mt-8 divide-y divide-line border-y border-line">
        {results.items.map((passage) => (
          <li key={`${passage.set_id} ${passage.section_position}`}>
            <PassageResult passage={passage} />
          </li>
        ))}
      </ol>
    </>
  );
}

function Limited({
  medications,
  onWiden,
}: {
  medications: string[];
  onWiden: () => void;
}) {
  return (
    <p className="mb-4 max-w-3xl text-lg">
      Showing only labels for{" "}
      <strong>{new Intl.ListFormat("en").format(medications)}</strong>.{" "}
      <button
        type="button"
        onClick={onWiden}
        className="cursor-pointer font-semibold text-accent hover:underline"
      >
        Search all labels
      </button>
    </p>
  );
}

function PassageResult({ passage }: { passage: Passage }) {
  const { set_id, version, section_position } = passage;
  return (
    <article className="grid gap-x-10 gap-y-4 py-9 lg:grid-cols-[17rem_minmax(0,1fr)]">
      <div>
        <h2 className="text-2xl leading-tight font-extrabold tracking-[-0.02em] [overflow-wrap:anywhere]">
          {passage.label_title}
        </h2>
        <p className="mt-1 mb-3 text-muted">{passage.manufacturer}</p>
        <CategoryBadge category={passage.category} />
      </div>
      <div className="max-w-[48rem]">
        {passage.headings && (
          <p className="font-semibold [overflow-wrap:anywhere]">
            {passage.headings}
          </p>
        )}
        <blockquote className="font-source">
          <SectionText text={passage.text} />
        </blockquote>
        <Link
          href={`/labels/${set_id}?version=${version}#section-${section_position}`}
          className="mt-5 inline-block font-semibold text-accent hover:underline"
        >
          Read this section in the label
        </Link>
      </div>
    </article>
  );
}
