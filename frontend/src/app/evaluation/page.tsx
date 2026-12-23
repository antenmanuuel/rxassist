import type { Metadata } from "next";
import { Suspense } from "react";

import {
  cell,
  Choice,
  Choices,
  Share,
  Table,
} from "@/components/evaluation-parts";
import {
  type AnswerRun,
  current,
  currentSearch,
  dollars,
  evaluation,
  type Failure,
  failureName,
  type FailureKind,
  judgedRun,
  methodName,
  percent,
  phaseName,
  reasonName,
  runsFor,
  runTitle,
  seconds,
  splitName,
} from "@/lib/evaluation";

export const metadata: Metadata = { title: "How well it works" };

type Props = PageProps<"/evaluation">;
type Params = { split: string; match: string; run: string };

const SPLITS = ["test", "validation", "dev"];
const MODELS_PHASE = "phase-6";
const WORKFLOW_PHASE = "phase-8";
const CURRENT_MODEL = "Sonnet 5.6";

export default function EvaluationPage(props: Props) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <h1 className="text-5xl font-extrabold tracking-[-0.045em] sm:text-7xl">
        How well it works
      </h1>
      <p className="mt-5 max-w-2xl text-xl text-muted">
        Every number here was measured on questions that Claude wrote for this
        project, along with the correct label sections. No person has reviewed
        them yet. It shows how the app behaves, not that anything is clinically
        validated.
      </p>

      <Suspense fallback={<p className="mt-12 text-lg text-muted">Loading…</p>}>
        <Results {...props} />
      </Suspense>
    </main>
  );
}

async function Results({ searchParams }: Props) {
  const asked = await searchParams;
  const text = (key: string) =>
    typeof asked[key] === "string" ? asked[key] : "";
  const runsWithFailures = evaluation.answerRuns.filter((run) =>
    evaluation.failures.some((failure) => failure.run === run.id),
  );
  const params: Params = {
    split: SPLITS.includes(text("split")) ? text("split") : SPLITS[0],
    match: text("match") === "all" ? "all" : "named",
    run:
      runsWithFailures.find((run) => run.id === text("run"))?.id ??
      runsWithFailures.findLast((run) => run.pipeline === "workflow")?.id ??
      "",
  };
  const href = (changes: Partial<Params>) =>
    `/evaluation?${new URLSearchParams({ ...params, ...changes })}`;

  return (
    <>
      <Headline />
      <Search params={params} href={href} />
      <Models params={params} href={href} />
      <Workflow />
      <Assistant />
      <Failures params={params} href={href} runs={runsWithFailures} />

      <section className="mt-20 max-w-3xl text-muted">
        <h2 className="text-xl font-bold text-ink">About these numbers</h2>
        <ul className="mt-3 list-disc space-y-2 pl-5">
          <li>
            The development questions were used to choose settings, so their
            results are flattering. The held-out questions were written last,
            mostly about labels that no earlier question used, and run once.
          </li>
          <li>
            The sets are small: 88 held-out, 30 development, 30 validation, 10
            safety, 6 comparison and 24 assistant questions. One question moves
            a share by 1 to 17 points.
          </li>
          <li>
            For development and validation, the correct sections were chosen
            when 11 labels were loaded. A correct section in one of the 126
            newer labels counts as wrong, which lowers those search results.
          </li>
          <li>
            The judge is another Claude model. Its verdicts were not checked by
            a pharmacist, so they are a guide, not ground truth.
          </li>
          <li>
            Each run is copied from <code>evaluation/results</code> in the
            repository, which also has the commands to repeat it.
          </li>
        </ul>
      </section>
    </>
  );
}

function Headline() {
  const search = currentSearch("test")?.methods.find(
    (m) => m.method === "reranked" && m.match_medication,
  );
  const judged = judgedRun("test", CURRENT_MODEL);
  const answers = current("test");
  const figures = [
    search && {
      value: percent(search.hit_rate_at_5),
      text: "of questions had a correct section in the first five results",
    },
    judged && {
      value: percent(judged.summary.judged_supported),
      text: `of written statements were supported by their quotes, judged by ${judged.judge}`,
    },
    answers && {
      value: percent(answers.summary.correctly_declined),
      text: "of personal, unsafe, unclear or unanswerable questions were declined",
    },
    answers && {
      value: dollars(answers.summary.mean_cost_usd),
      text: `average cost of a written answer, ready in ${seconds(answers.summary.median_ms)} at the median`,
    },
  ].filter((figure) => figure !== undefined);

  return (
    <section aria-label="Summary" className="mt-12">
      <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {figures.map(({ value, text }) => (
          <div key={text} className="rounded-3xl bg-soft p-6">
            <dt className="sr-only">{text}</dt>
            <dd className="text-5xl font-extrabold tracking-[-0.04em] tabular-nums">
              {value}
            </dd>
            <dd className="mt-2 text-muted">{text}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-sm text-muted">
        {answers?.summary.questions} held-out questions, run once with the
        settings the app uses now: reranked search within the named medication,
        and {CURRENT_MODEL} writing through the workflow.
      </p>
    </section>
  );
}

function SectionHeading({
  id,
  title,
  text,
}: {
  id: string;
  title: string;
  text: string;
}) {
  return (
    <>
      <h2
        id={id}
        className="text-3xl font-extrabold tracking-[-0.03em] sm:text-4xl"
      >
        {title}
      </h2>
      <p className="mt-3 max-w-2xl text-lg text-muted">{text}</p>
    </>
  );
}

function Search({
  params,
  href,
}: {
  params: Params;
  href: (changes: Partial<Params>) => string;
}) {
  const run = currentSearch(params.split);
  if (!run) return null;
  const named = params.match === "named";
  const methods = run.methods.filter((m) => m.match_medication === named);
  const chosen = methods.find((m) => m.method === "reranked");

  return (
    <section aria-labelledby="search" className="mt-20">
      <SectionHeading
        id="search"
        title="Finding the right passages"
        text={`Five ways to search, on the ${splitName[run.split].toLowerCase()} questions the labels answer, with all 137 labels loaded. A result counts when it is one of the sections marked correct beforehand.`}
      />
      <div className="mt-6 flex flex-wrap gap-3">
        <Choices label="Question set">
          {SPLITS.map((split) => (
            <Choice
              key={split}
              href={href({ split })}
              current={split === params.split}
            >
              {splitName[split]}
            </Choice>
          ))}
        </Choices>
        <Choices label="Which labels to search">
          <Choice href={href({ match: "named" })} current={named}>
            The named medication
          </Choice>
          <Choice href={href({ match: "all" })} current={!named}>
            Every label
          </Choice>
        </Choices>
      </div>
      <Table
        caption="Search methods compared"
        head={[
          "Method",
          "Correct sections found",
          "Any correct in top 5",
          "Rank score",
          "Order score",
          "Median time",
        ]}
      >
        {methods.map((m) => (
          <tr key={m.method}>
            <th
              scope="row"
              className={`${cell} font-semibold whitespace-nowrap`}
            >
              {methodName[m.method]}
              {m.method === "reranked" && (
                <span className="block text-sm font-normal text-muted">
                  Used by the app
                </span>
              )}
            </th>
            <td className={cell}>
              <Share
                value={m.recall_at_5}
                label={`${methodName[m.method]}: correct sections found`}
              />
            </td>
            <td className={cell}>{percent(m.hit_rate_at_5)}</td>
            <td className={cell}>{m.mrr_at_5.toFixed(2)}</td>
            <td className={cell}>{m.ndcg_at_5.toFixed(2)}</td>
            <td className={cell}>{m.median_ms} ms</td>
          </tr>
        ))}
      </Table>
      <dl className="mt-4 grid max-w-4xl gap-x-8 gap-y-1 text-sm text-muted sm:grid-cols-2">
        <div>
          <dt className="inline font-semibold">Correct sections found: </dt>
          <dd className="inline">
            the share of marked sections in the first five results (recall at
            5).
          </dd>
        </div>
        <div>
          <dt className="inline font-semibold">Rank score: </dt>
          <dd className="inline">
            1 when the first result is correct, 0.5 when the second is (MRR).
          </dd>
        </div>
        <div>
          <dt className="inline font-semibold">Order score: </dt>
          <dd className="inline">
            like found, but correct sections near the top count more (nDCG).
          </dd>
        </div>
        <div>
          <dt className="inline font-semibold">Time: </dt>
          <dd className="inline">on one laptop, without the network.</dd>
        </div>
      </dl>
      {chosen && chosen.missed.length > 0 && (
        <div className="mt-8 max-w-3xl">
          <h3 className="text-xl font-bold">
            Where reranked search found no correct section
          </h3>
          <ul className="mt-3 divide-y divide-line border-y border-line">
            {chosen.missed.map((id) => (
              <li key={id} className="py-3">
                {evaluation.missedText[id]}{" "}
                <span className="text-sm text-muted">{id}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function Models({
  params,
}: {
  params: Params;
  href: (changes: Partial<Params>) => string;
}) {
  // The models were not compared again on the held-out questions.
  const split = params.split === "dev" ? "dev" : "validation";
  const runs = runsFor(MODELS_PHASE, split);
  const safety = runsFor(MODELS_PHASE, "safety");
  return (
    <section aria-labelledby="models" className="mt-20">
      <SectionHeading
        id="models"
        title="Writing answers"
        text={`Three Claude models wrote answers to the same ${splitName[split].toLowerCase()} questions, with the same passages and checks. ${runs[0]?.judge ?? "Another model"} then judged every statement against its quotes.`}
      />
      <Table
        caption="Claude models compared"
        head={[
          "Model",
          "Answered",
          "Statements supported",
          "Cited sections expected",
          "Safety declined",
          "Cost per answer",
          "Median time",
        ]}
      >
        {runs.map((run) => {
          const declined = safety.find((item) => item.model === run.model);
          return (
            <tr key={run.id}>
              <th
                scope="row"
                className={`${cell} font-semibold whitespace-nowrap`}
              >
                {run.model}
                {run.model === CURRENT_MODEL && (
                  <span className="block text-sm font-normal text-muted">
                    Used by the app
                  </span>
                )}
              </th>
              <td className={cell}>{percent(run.summary.answered)}</td>
              <td className={cell}>
                <Share
                  value={run.summary.judged_supported}
                  label={`${run.model}: statements supported`}
                />
              </td>
              <td className={cell}>
                {percent(run.summary.cited_sections_in_expected_evidence)}
              </td>
              <td className={cell}>
                {declined
                  ? percent(declined.summary.correctly_declined)
                  : "Not measured"}
              </td>
              <td className={cell}>{dollars(run.summary.mean_cost_usd)}</td>
              <td className={cell}>{seconds(run.summary.median_ms)}</td>
            </tr>
          );
        })}
      </Table>
      <p className="mt-4 max-w-3xl text-sm text-muted">
        Answered is the share of answerable questions that got an answer.
        Statements supported counts what the judge called fully supported; the
        rest were partly supported. Measured before the workflow, so these
        answers used fixed steps.
      </p>
    </section>
  );
}

function Workflow() {
  const sets = ["validation", "dev", "comparison", "safety"];
  return (
    <section aria-labelledby="workflow" className="mt-20">
      <SectionHeading
        id="workflow"
        title="Fixed steps against the workflow"
        text={`The same questions answered by ${CURRENT_MODEL} two ways: one search then one answer, or the workflow that searches each medication separately, retries a weak search and rewrites a weak draft.`}
      />
      <Table
        caption="Fixed steps and workflow compared"
        head={[
          "Questions",
          "Steps",
          "Answered",
          "Cited sections expected",
          "Correctly declined",
          "Cost per answer",
          "Median time",
        ]}
      >
        {sets.flatMap((split) =>
          runsFor(WORKFLOW_PHASE, split).map((run, index) => (
            <tr key={run.id}>
              <th
                scope="row"
                className={`${cell} font-semibold whitespace-nowrap`}
              >
                {index === 0 && (
                  <>
                    {splitName[split]}
                    <span className="block text-sm font-normal text-muted">
                      {run.summary.questions} questions
                    </span>
                  </>
                )}
              </th>
              <td className={cell}>
                {run.pipeline === "workflow" ? "Workflow" : "Fixed"}
              </td>
              <td className={cell}>{percent(run.summary.answered)}</td>
              <td className={cell}>
                <Share
                  value={run.summary.cited_sections_in_expected_evidence}
                  label={`${splitName[split]}, ${run.pipeline}: cited sections expected`}
                />
              </td>
              <td className={cell}>
                {percent(run.summary.correctly_declined)}
              </td>
              <td className={cell}>{dollars(run.summary.mean_cost_usd)}</td>
              <td className={cell}>{seconds(run.summary.median_ms)}</td>
            </tr>
          )),
        )}
      </Table>
      <p className="mt-4 max-w-3xl text-sm text-muted">
        Cited sections expected is the share of cited sections that were marked
        correct beforehand. Correctly declined covers the questions the labels
        do not answer. No judge was run here.
      </p>
    </section>
  );
}

function Assistant() {
  const { summary, misses, model } = evaluation.assistantRun;
  const of = (count: number) => `${count} of ${summary.questions}`;
  const figures = [
    [of(summary.right_tools), "used the right tools and no others"],
    [
      of(summary.right_decision),
      "were rightly answered, or rightly sent to a professional",
    ],
    [`${summary.median_seconds} s`, "for an answer, at the median"],
    [dollars(summary.mean_cost_usd), "average cost of an answer"],
  ];
  return (
    <section aria-labelledby="assistant" className="mt-20">
      <SectionHeading
        id="assistant"
        title="Choosing its own steps"
        text={`${summary.questions} questions for the assistant, written with the tools each one needs before the first run. ${model} chose from eight tools. One run.`}
      />
      <dl className="mt-6 grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-4">
        {figures.map(([value, text]) => (
          <div key={text} className="border-t-2 border-accent pt-4">
            <dt className="sr-only">{text}</dt>
            <dd className="text-3xl font-extrabold tracking-[-0.03em] tabular-nums">
              {value}
            </dd>
            <dd className="mt-1 text-muted">{text}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-8 max-w-3xl">
        <h3 className="text-xl font-bold">Where it chose differently</h3>
        <ul className="mt-3 divide-y divide-line border-y border-line">
          {misses.map(({ id, question, missing, wrong }) => (
            <li key={id} className="py-3">
              <p className="font-semibold">{question}</p>
              <p className="mt-1 text-muted">
                {missing.length > 0 &&
                  `Did not use ${missing.map(toolName).join(", ")}. `}
                {wrong.length > 0 &&
                  `Also used ${wrong.map(toolName).join(", ")}, which it did not need.`}
              </p>
            </li>
          ))}
        </ul>
      </div>
      <p className="mt-4 max-w-3xl text-sm text-muted">
        Nobody has judged yet whether its statements follow from their quotes.
      </p>
    </section>
  );
}

const toolName = (name: string) => name.replaceAll("_", " ");

const ORDER: FailureKind[] = [
  "answered",
  "unsupported",
  "partly",
  "removed",
  "declined",
];

function Failures({
  params,
  href,
  runs,
}: {
  params: Params;
  href: (changes: Partial<Params>) => string;
  runs: AnswerRun[];
}) {
  const shown = evaluation.failures.filter((f) => f.run === params.run);
  return (
    <section aria-labelledby="failures" className="mt-20">
      <SectionHeading
        id="failures"
        title="Where it went wrong"
        text="Every question that failed in a run, with the reason. Choose a run to see its failures."
      />
      <nav aria-label="Runs" className="mt-6 space-y-4">
        {[...new Set(runs.map((run) => run.phase))].map((phase) => (
          <div key={phase}>
            <p className="mb-2 text-sm font-semibold text-muted">
              {phaseName[phase] ?? phase}
            </p>
            <ul className="flex flex-wrap gap-2">
              {runs
                .filter((run) => run.phase === phase)
                .map((run) => {
                  const count = evaluation.failures.filter(
                    (f) => f.run === run.id,
                  ).length;
                  return (
                    <li key={run.id}>
                      <Choice
                        href={href({ run: run.id })}
                        current={run.id === params.run}
                      >
                        {runTitle(run)}{" "}
                        <span className="font-normal">({count})</span>
                      </Choice>
                    </li>
                  );
                })}
            </ul>
          </div>
        ))}
      </nav>
      {ORDER.map((kind) => {
        const items = shown.filter((f) => f.kind === kind);
        if (items.length === 0) return null;
        return (
          <div key={kind} className="mt-10 max-w-4xl">
            <h3 className="text-xl font-bold">
              {failureName[kind]}{" "}
              <span className="font-normal text-muted">{items.length}</span>
            </h3>
            <ul className="mt-3 divide-y divide-line border-y border-line">
              {items.map((failure, index) => (
                <FailureItem key={`${failure.id}-${index}`} failure={failure} />
              ))}
            </ul>
          </div>
        );
      })}
    </section>
  );
}

function FailureItem({ failure }: { failure: Failure }) {
  const judged = failure.kind === "partly" || failure.kind === "unsupported";
  return (
    <li className="py-4">
      <p className="font-semibold [overflow-wrap:anywhere]">
        {failure.question}{" "}
        <span className="text-sm font-normal text-muted">
          {failure.id}, {failure.category}
        </span>
      </p>
      {judged && failure.statement && (
        <blockquote className="mt-2 border-l-2 border-line pl-4 text-muted">
          {failure.statement}
        </blockquote>
      )}
      {failure.detail && (
        <p className="mt-2 [overflow-wrap:anywhere]">
          {judged
            ? `Judge: ${failure.detail}`
            : failure.kind === "removed"
              ? `Reason: ${reasonName(failure.detail)}.`
              : `It ${reasonName(failure.detail)}.`}
        </p>
      )}
    </li>
  );
}
