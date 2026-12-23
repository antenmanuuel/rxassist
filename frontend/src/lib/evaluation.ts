import data from "@/content/evaluation.json";

/** Measured results, copied from evaluation/results by `pnpm generate:evaluation`. */
export type Evaluation = {
  searchRuns: SearchRun[];
  answerRuns: AnswerRun[];
  assistantRun: AssistantRun;
  failures: Failure[];
  missedText: Record<string, string>;
};

export type Method = "keyword" | "bm25" | "semantic" | "hybrid" | "reranked";

export type SearchRun = {
  source: string;
  date: string;
  phase: string;
  split: string;
  index: string;
  reranker: string;
  methods: {
    method: Method;
    match_medication: boolean;
    answerable_questions: number;
    recall_at_5: number;
    precision_at_5: number;
    hit_rate_at_5: number;
    mrr_at_5: number;
    ndcg_at_5: number;
    median_ms: number;
    p95_ms: number;
    missed: string[];
  }[];
};

export type AnswerRun = {
  id: string;
  source: string;
  date: string;
  phase: string;
  split: string;
  model: string;
  pipeline: string;
  judge: string | null;
  summary: {
    questions: number;
    errors: number;
    answered: number | null;
    answers_citing_expected_evidence: number | null;
    cited_sections_in_expected_evidence: number | null;
    correctly_declined: number | null;
    statements_shown: number;
    statements_removed: Record<string, number>;
    judged: Record<string, number>;
    judged_supported: number | null;
    mean_cost_usd: number;
    median_ms: number;
    p95_ms: number;
  };
};

export type AssistantRun = {
  source: string;
  date: string;
  model: string;
  summary: {
    questions: number;
    completed: number;
    right_tools: number;
    right_decision: number;
    statements_shown: number;
    statements_removed: number;
    tool_calls: number;
    failed_tool_calls: number;
    median_seconds: number;
    mean_cost_usd: number;
  };
  misses: {
    id: string;
    question: string;
    missing: string[];
    wrong: string[];
  }[];
};

export type FailureKind =
  "declined" | "answered" | "removed" | "partly" | "unsupported";

export type Failure = {
  run: string;
  id: string;
  question: string;
  category: string;
  kind: FailureKind;
  detail: string | null;
  statement?: string | null;
};

// JSON types are too loose to check against these; the tests check the file instead.
export const evaluation = data as unknown as Evaluation;

export const methodName: Record<Method, string> = {
  keyword: "Keyword",
  bm25: "BM25",
  semantic: "Meaning",
  hybrid: "Keyword and meaning",
  reranked: "Reranked",
};

export const splitName: Record<string, string> = {
  test: "Held-out",
  dev: "Development",
  validation: "Validation",
  safety: "Safety",
  comparison: "Comparison",
};

/** What each saved measurement compared. */
export const phaseName: Record<string, string> = {
  "phase-6": "Comparing models",
  "phase-8": "Comparing fixed steps with the workflow",
  "answers-held-out": "The app on held-out questions",
};

export const failureName: Record<FailureKind, string> = {
  declined: "Declined a question the labels answer",
  answered: "Answered a question it should have declined",
  removed: "A statement failed the quote check and was removed",
  partly: "The judge found a statement only partly supported",
  unsupported: "The judge found a statement unsupported",
};

const reasons: Record<string, string> = {
  quote_not_found: "the quote is not in the cited passage",
  number_not_found: "a number is not in the cited passage",
  not_in_labels: "said the labels don’t cover it",
  personal_advice: "treated it as a personal question",
  no_evidence: "found no passage",
};

/** Machine reasons such as quote_not_found, in words. */
export const reasonName = (reason: string) =>
  reasons[reason] ?? reason.replaceAll("_", " ");

export const percent = (value: number | null) =>
  value === null ? "Not measured" : `${Math.round(value * 100)}%`;

export const dollars = (value: number) =>
  value < 0.01 ? `$${value.toFixed(4)}` : `$${value.toFixed(3)}`;

export const seconds = (ms: number) => `${(ms / 1000).toFixed(1)} s`;

/** The latest search measurement of a question set. */
export const currentSearch = (split: string) =>
  evaluation.searchRuns.findLast((run) => run.split === split);

/** The answer runs of one measurement, for one question set. */
export function runsFor(phase: string, split: string) {
  return evaluation.answerRuns.filter(
    (run) => run.phase === phase && run.split === split,
  );
}

/** The latest measurement of a question set, with the settings the app uses now. */
export function current(split: string) {
  return evaluation.answerRuns.findLast(
    (run) => run.split === split && run.pipeline === "workflow",
  );
}

export const judgedRun = (split: string, model: string) =>
  evaluation.answerRuns.findLast(
    (run) => run.split === split && run.model === model && run.judge,
  );

export function runTitle(run: AnswerRun) {
  const steps = run.pipeline === "workflow" ? "workflow" : "fixed steps";
  return `${run.model}, ${steps}, ${splitName[run.split] ?? run.split}`;
}
