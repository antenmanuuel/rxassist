// Turns the saved evaluation results into the small file the evaluation page reads.
// The numbers are copied, never recomputed or rounded here, so the page shows what was
// measured. Run with `pnpm generate:evaluation` after adding a results file.

import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const root = new URL("../../evaluation/", import.meta.url).pathname;
const output = new URL("../src/content/evaluation.json", import.meta.url)
  .pathname;

const read = (path) => JSON.parse(readFileSync(path, "utf8"));
const questions = new Map(
  readdirSync(root)
    .filter((name) => name.startsWith("questions-"))
    .flatMap((name) => read(join(root, name)).questions)
    .map((question) => [question.id, question]),
);

/** claude-sonnet-5-6 becomes Sonnet 5.6. */
const modelName = (id) =>
  id
    .replace(/^claude-/, "")
    .replace(
      /^(\w)(\w*)-(\d+)-(\d+)$/,
      (_, a, b, major, minor) => `${a.toUpperCase()}${b} ${major}.${minor}`,
    );

const searchRuns = [];
const answerRuns = [];
const failures = [];
let assistantRun = null;

for (const name of readdirSync(join(root, "results")).sort()) {
  const [, date, phase] = name.match(/^(\d{4}-\d{2}-\d{2})-(.+)\.json$/) ?? [];
  if (!date) continue;
  const source = `evaluation/results/${name}`;
  const saved = read(join(root, "results", name));
  if (phase === "assistant") {
    assistantRun = {
      source,
      date,
      model: modelName(saved.model),
      summary: saved.summary,
      misses: saved.questions
        .filter((question) => question.missing.length || question.wrong.length)
        .map(({ id, question, missing, wrong }) => ({
          id,
          question,
          missing,
          wrong,
        })),
    };
    continue;
  }
  for (const run of saved) {
    if (run.results) {
      searchRuns.push({
        source,
        date,
        phase,
        split: run.split,
        index: run.index,
        reranker: run.reranker,
        methods: run.results.map(({ questions: found, ...metrics }) => ({
          ...metrics,
          missed: found
            .filter((question) => question.relevant_ranks.length === 0)
            .map((question) => question.id),
        })),
      });
      continue;
    }
    const id = `${phase}/${run.model}/${run.pipeline ?? "fixed"}/${run.split}`;
    answerRuns.push({
      id,
      source,
      date,
      phase,
      split: run.split,
      model: modelName(run.model),
      pipeline: run.pipeline ?? "fixed",
      judge: run.judge ? modelName(run.judge) : null,
      summary: run.summary,
    });
    for (const question of run.questions) {
      const base = {
        run: id,
        id: question.id,
        question: question.question,
        category: question.category,
      };
      if (question.answerable && question.decision !== "answer") {
        failures.push({ ...base, kind: "declined", detail: question.decision });
      }
      if (!question.answerable && question.decision === "answer") {
        failures.push({ ...base, kind: "answered", detail: null });
      }
      for (const reason of question.removed) {
        failures.push({ ...base, kind: "removed", detail: reason });
      }
      for (const judged of question.judged ?? []) {
        if (judged.verdict === "supported") continue;
        failures.push({
          ...base,
          kind: judged.verdict,
          statement: question.statements[judged.statement - 1]?.text ?? null,
          detail: judged.reason,
        });
      }
    }
  }
}

// The text of each question the search missed, so the page can show it.
const missedText = Object.fromEntries(
  searchRuns
    .flatMap((run) => run.methods.flatMap((method) => method.missed))
    .sort()
    .map((id) => [id, questions.get(id)?.question ?? id]),
);

writeFileSync(
  output,
  `${JSON.stringify({ searchRuns, answerRuns, assistantRun, failures, missedText }, null, 1)}\n`,
);
console.log(
  `${searchRuns.length} search runs, ${answerRuns.length} answer runs, ${failures.length} failures`,
);
