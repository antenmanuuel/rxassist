"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";

import { readEvents } from "@/lib/answers";
import {
  type AssistantAnswer,
  type AssistantStreamEvent,
  describeStep,
  type Step,
} from "@/lib/assistant";
import { MAX_QUESTION } from "@/lib/search";
import type { Writer } from "@/lib/writer";

import { StoreCard } from "./nearby-stores";
import { SymptomHelp, WhichMedicine } from "./symptom-help";
import {
  Button,
  CitedStatement,
  CopyButton,
  type Failure,
  failures,
  Message,
  Notices,
  WrittenBy,
} from "./written-answer";
import { WriterText } from "./writer-text";

const examples = [
  "Compare the warnings of Advil and Tylenol, and where can I buy them near 60603?",
  "I have heartburn and live in 60614. What can I buy, and where?",
  "When did the Jantoven label last change, and what does it say about bleeding?",
];

type State =
  | { step: "idle" }
  | { step: "working" }
  | { step: "done"; result: AssistantAnswer }
  | { step: "failed"; reason: Failure };

/** Runs only when asked, because each question costs money. */
export function ToolAssistant({ writer }: { writer: Promise<Writer | null> }) {
  const id = useId();
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const [steps, setSteps] = useState<Step[]>([]);
  const [state, setState] = useState<State>({ step: "idle" });
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function run() {
    const controller = new AbortController();
    request.current = controller;
    setAsked(question.trim());
    setSteps([]);
    setState({ step: "working" });
    let last: State = { step: "failed", reason: "model_unavailable" };
    try {
      const response = await fetch("/api/assistant", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim() }),
        signal: controller.signal,
      });
      if (response.ok && response.body) {
        for await (const event of readEvents<AssistantStreamEvent>(
          response.body,
        )) {
          if (event.type === "tool_started") {
            setSteps((all) => [...all, event]);
          } else if (event.type === "tool_finished") {
            setSteps((all) =>
              all.map((step) =>
                step.id === event.id ? { ...step, ok: event.ok } : step,
              ),
            );
          } else if (event.type === "assistant_answer") {
            last = { step: "done", result: event };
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
    if (!controller.signal.aborted) setState(last);
  }

  function stop() {
    request.current?.abort();
    setSteps([]);
    setState({ step: "idle" });
  }

  const working = state.step === "working";
  return (
    <>
      <form
        className="mt-10 max-w-4xl"
        onSubmit={(event) => {
          event.preventDefault();
          void run();
        }}
      >
        <label htmlFor={id} className="sr-only">
          Your question
        </label>
        <textarea
          id={id}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          maxLength={MAX_QUESTION}
          rows={3}
          required
          disabled={working}
          placeholder="Ask about a label, a symptom or a store"
          className="block w-full resize-none rounded-3xl border border-field-line bg-field p-6 text-xl shadow-search placeholder:text-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:text-muted sm:text-2xl"
        />
        <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3">
          {working ? (
            <Button onClick={stop}>Stop</Button>
          ) : (
            <button
              type="submit"
              disabled={!question.trim()}
              className="cursor-pointer rounded-full bg-accent px-7 py-3.5 text-lg font-semibold text-on-accent active:scale-[0.98] disabled:cursor-default disabled:opacity-50"
            >
              Ask
            </button>
          )}
          <p className="flex-1 basis-64 text-muted">
            <WriterText writer={writer}>
              {(known) =>
                known
                  ? `Your question goes to ${known.assistant}, made by ${known.company}.`
                  : "Your question goes to a company that runs the AI."
              }
            </WriterText>{" "}
            Leave out names and other personal details.
          </p>
        </div>
      </form>

      {state.step === "idle" && (
        <section aria-labelledby={`${id}-examples`} className="mt-14">
          <h2
            id={`${id}-examples`}
            className="text-2xl font-extrabold tracking-[-0.02em]"
          >
            Start with one of these
          </h2>
          <ul className="mt-5 grid gap-3 md:grid-cols-3">
            {examples.map((example, index) => (
              <li key={example}>
                <button
                  type="button"
                  onClick={() => setQuestion(example)}
                  className={`${["bg-topic-warnings", "bg-topic-dosing", "bg-topic-interactions"][index]} h-full w-full cursor-pointer rounded-3xl p-6 text-left text-lg font-semibold text-topic-ink active:scale-[0.99]`}
                >
                  {example}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {state.step !== "idle" && (
        <div className="mt-12 grid gap-x-14 gap-y-10 lg:grid-cols-[20rem_1fr]">
          <Trail steps={steps} working={working} />
          <div aria-live="polite" className="min-w-0">
            {working && (
              <p className="text-2xl font-extrabold tracking-[-0.02em] motion-safe:animate-pulse sm:text-3xl">
                {steps.length === 0
                  ? "Deciding what to look up"
                  : steps.some(({ ok }) => ok === undefined)
                    ? "Looking it up"
                    : "Reading what came back"}
              </p>
            )}
            {state.step === "failed" && (
              <p className="text-xl font-semibold">{failures[state.reason]}</p>
            )}
            {state.step === "done" && (
              <Result question={asked} result={state.result} writer={writer} />
            )}
          </div>
        </div>
      )}
    </>
  );
}

function Trail({ steps, working }: { steps: Step[]; working: boolean }) {
  if (steps.length === 0 && !working) return null;
  return (
    <section
      aria-label="Steps the assistant chose"
      className="self-start rounded-3xl bg-soft p-6 lg:sticky lg:top-24"
    >
      <h2 className="text-xl font-extrabold tracking-[-0.02em]">
        Steps it chose
      </h2>
      {steps.length === 0 ? (
        <p className="mt-2 text-muted">None yet</p>
      ) : (
        <ol className="mt-4 space-y-3">
          {steps.map((step) => (
            <li key={step.id} className="flex gap-3 [overflow-wrap:anywhere]">
              <span
                aria-hidden
                className={`mt-1.5 size-3 shrink-0 rounded-full ${step.ok === undefined ? "bg-accent motion-safe:animate-pulse" : step.ok ? "bg-accent" : "bg-problem"}`}
              />
              <span>
                {describeStep(step)}
                {step.ok === false && (
                  <span className="block text-problem">
                    This did not work, so it went on without it
                  </span>
                )}
              </span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function Result({
  question,
  result,
  writer,
}: {
  question: string;
  result: AssistantAnswer;
  writer: Promise<Writer | null>;
}) {
  const { answer, stores, histories, danger_signs: signs } = result;
  if (result.need === "which_medicine") return <WhichMedicine />;
  if (result.need !== "nothing") {
    // The same messages as the search page. The question never reached the model.
    return (
      <SymptomHelp
        question={question}
        assistant={
          // Shown if that page's own check fails or sees nothing in the question.
          result.need === "ask_first" ? (
            <Message title="Ask a doctor or pharmacist first">
              This needs someone who knows the situation.
            </Message>
          ) : (
            <Message title="This may need help right now">
              Call 911 in an emergency. In a crisis, call or text 988, day and
              night.
            </Message>
          )
        }
      >
        {null}
      </SymptomHelp>
    );
  }
  if (answer.decision === "personal_advice") {
    return (
      <Message title="This one is for your doctor or pharmacist">
        It asks what to do in a personal situation, and a label can’t answer
        that. You can still ask what a label says in general.
      </Message>
    );
  }
  if (answer.decision === "not_in_labels") {
    return (
      <Message title="The labels here don’t answer that">
        Nothing the assistant found settles the question, so there is no answer
        to show.
      </Message>
    );
  }
  return (
    <div className="space-y-12">
      {signs.length > 0 && (
        <section className="rounded-3xl bg-topic-avoid p-6 text-topic-ink sm:p-8">
          <h2 className="text-2xl font-extrabold tracking-[-0.02em]">
            See a doctor first if any of this fits
          </h2>
          <ul className="mt-4 space-y-2 text-lg">
            {signs.map((sign) => (
              <li key={`${sign.set_id} ${sign.text}`}>
                {sign.text}{" "}
                <Link
                  href={`/labels/${sign.set_id}?version=${sign.version}#section-${sign.section_position}`}
                  className="font-semibold underline underline-offset-4"
                >
                  {sign.label_title}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
      {answer.statements.length > 0 && (
        <section
          aria-label="Answer"
          className="rounded-[2rem] bg-tint p-6 sm:p-10"
        >
          <ol className="max-w-3xl space-y-6">
            {answer.statements.map((statement, index) => (
              <li key={index}>
                <CitedStatement
                  statement={statement}
                  sources={answer.sources}
                />
              </li>
            ))}
          </ol>
          <Notices answer={answer} />
          <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-4 border-t border-ink/10 pt-6">
            <CopyButton answer={answer} />
            <p className="max-w-2xl flex-1 basis-72 text-muted">
              <WrittenBy writer={writer} /> Each quote was found in the label,
              but the wording around it can still be wrong. Not medical advice.
            </p>
          </div>
        </section>
      )}
      {histories.map((history) => (
        <section key={history.set_id}>
          <h2 className="text-2xl font-extrabold tracking-[-0.02em]">
            Versions stored here
          </h2>
          <ul className="mt-4 space-y-2 text-lg">
            {history.versions.map(({ version, effective_date }) => (
              <li key={version}>
                <Link
                  href={`/labels/${history.set_id}?version=${version}`}
                  className="font-semibold text-accent hover:underline"
                >
                  Version {version}
                </Link>
                , in effect from {longDate(effective_date)}
              </li>
            ))}
          </ul>
        </section>
      ))}
      {stores.length > 0 && (
        <section>
          <h2 className="text-2xl font-extrabold tracking-[-0.02em]">
            Stores nearby
          </h2>
          <p className="mt-1 text-muted">
            Distances are in a straight line from the middle of the ZIP code.
            Call to ask what is in stock.
          </p>
          <ul className="mt-5 grid gap-3 md:grid-cols-2">
            {stores.map((store) => (
              <li
                key={`${store.name} ${store.address}`}
                className="rounded-3xl bg-soft p-6"
              >
                <StoreCard store={store} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

const longDate = (date: string) =>
  new Date(`${date}T00:00:00Z`).toLocaleDateString("en-US", {
    dateStyle: "long",
    timeZone: "UTC",
  });
