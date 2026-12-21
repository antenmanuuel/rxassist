export type Method = "reranked" | "bm25";

export const MAX_QUESTION = 300;

export const isMethod = (value: unknown): value is Method =>
  value === "reranked" || value === "bm25";

/**
 * Address of the results for a question.
 *
 * Browsers never send the part after "#" to a server. A question can be about someone's
 * health, so this keeps it out of server logs while links and the back button still work.
 */
export const searchPath = (question: string) =>
  `/search#${encodeURIComponent(question.trim())}`;

export function readQuestion(hash: string): string {
  try {
    return decodeURIComponent(hash.replace(/^#/, "")).trim();
  } catch {
    return "";
  }
}
