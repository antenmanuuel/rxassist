import { nameIngredients } from "./format";
import type { components } from "./api/schema";

export type Answer = components["schemas"]["AnswerEvent"];
export type Statement = Answer["statements"][number];
export type Source = Answer["sources"][number];
export type Stage = components["schemas"]["Stage"];
export type FailureReason = components["schemas"]["FailedEvent"]["reason"];
export type AnswerStreamEvent =
  | components["schemas"]["ProgressEvent"]
  | Answer
  | components["schemas"]["FailedEvent"];

/** Reads server-sent events, however the network splits them. */
export async function* readEvents<Event = AnswerStreamEvent>(
  body: ReadableStream<Uint8Array>,
): AsyncGenerator<Event> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let waiting = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) return;
    waiting += decoder.decode(value, { stream: true });
    const lines = waiting.split(/\r?\n/);
    waiting = lines.pop() ?? "";
    for (const line of lines) {
      // The API puts each event on one line. Other lines keep the connection alive.
      if (line.startsWith("data:")) yield JSON.parse(line.slice(5));
    }
  }
}

/** The answer as text to paste elsewhere, with its sources. */
export function toPlainText(answer: Answer, origin: string): string {
  const statements = answer.statements.map(
    ({ text, ingredients, citations }) => {
      const numbers = [...new Set(citations.map(({ source }) => source))];
      const about = ingredients.length
        ? `${nameIngredients(ingredients)}: `
        : "";
      return `${about}${text} ${numbers.map((number) => `[${number}]`).join("")}`;
    },
  );
  const sources = answer.sources.map(
    (source) =>
      `[${source.number}] ${source.label_title}, ${source.manufacturer}. ${origin}${sourcePath(source)}`,
  );
  return [
    ...statements,
    "",
    ...sources,
    "",
    "Written by AI from public drug labels. Not medical advice.",
  ].join("\n");
}

export const sourcePath = ({ set_id, version, section_position }: Source) =>
  `/labels/${set_id}?version=${version}#section-${section_position}`;
