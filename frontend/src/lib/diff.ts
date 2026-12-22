import type { Section } from "./labels";

export type Part = { kind: "same" | "added" | "removed"; text: string };

/** Above this many word pairs, a section is shown as old and new text instead. */
const MAX_CELLS = 4_000_000;

/** Words and the spaces between them, so that joining the tokens gives the text back. */
const tokens = (text: string) => text.match(/\s+|[^\s]+/g) ?? [];

/**
 * The words removed from `before` and added in `after`, in order.
 *
 * Label revisions usually change a few sentences in a long section, so the shared start
 * and end are set aside first and only the middle is compared word by word (longest
 * common subsequence). Returns null when the middle is too long to compare quickly.
 */
export function diffWords(before: string, after: string): Part[] | null {
  const a = tokens(before);
  const b = tokens(after);
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  let end = 0;
  while (
    end < a.length - start &&
    end < b.length - start &&
    a[a.length - 1 - end] === b[b.length - 1 - end]
  ) {
    end++;
  }
  const midA = a.slice(start, a.length - end);
  const midB = b.slice(start, b.length - end);
  if (midA.length * midB.length > MAX_CELLS) return null;

  // lengths[i][j]: the longest common run of midA from i and midB from j.
  const width = midB.length + 1;
  const lengths = new Uint32Array((midA.length + 1) * width);
  for (let i = midA.length - 1; i >= 0; i--) {
    for (let j = midB.length - 1; j >= 0; j--) {
      lengths[i * width + j] =
        midA[i] === midB[j]
          ? lengths[(i + 1) * width + j + 1] + 1
          : Math.max(lengths[(i + 1) * width + j], lengths[i * width + j + 1]);
    }
  }

  const parts: Part[] = [];
  const push = (kind: Part["kind"], text: string) => {
    const last = parts.at(-1);
    if (last?.kind === kind) last.text += text;
    else parts.push({ kind, text });
  };
  if (start > 0) push("same", a.slice(0, start).join(""));
  let i = 0;
  let j = 0;
  while (i < midA.length || j < midB.length) {
    if (i < midA.length && j < midB.length && midA[i] === midB[j]) {
      push("same", midA[i]);
      i++;
      j++;
    } else if (
      i < midA.length &&
      (j === midB.length ||
        lengths[(i + 1) * width + j] >= lengths[i * width + j + 1])
    ) {
      push("removed", midA[i++]);
    } else {
      push("added", midB[j++]);
    }
  }
  if (end > 0) push("same", a.slice(a.length - end).join(""));
  return joinChanges(parts);
}

/**
 * One edit often matches only the spaces between words, which splits it into many small
 * changes. A change that continues after only spaces is shown as one removal, then one
 * addition, with the spaces on both sides.
 */
function joinChanges(parts: Part[]): Part[] {
  const joined: Part[] = [];
  let removed = "";
  let added = "";
  const flush = () => {
    if (removed) joined.push({ kind: "removed", text: removed });
    if (added) joined.push({ kind: "added", text: added });
    removed = "";
    added = "";
  };
  parts.forEach((part, index) => {
    const between =
      part.kind === "same" &&
      /^\s+$/.test(part.text) &&
      (removed || added) &&
      parts[index + 1] !== undefined;
    if (part.kind === "removed") removed += part.text;
    else if (part.kind === "added") added += part.text;
    else if (between) {
      removed += part.text;
      added += part.text;
    } else {
      flush();
      joined.push(part);
    }
  });
  flush();
  return joined;
}

/** Long unchanged text is cut to a few words on each side of a change. */
export function trimSame(parts: Part[], words = 25): Part[] {
  const keep = words * 2; // Words and the spaces after them are separate tokens.
  return parts.map((part, index) => {
    const all = tokens(part.text);
    if (part.kind !== "same" || parts.length === 1) return part;
    const first = index === 0;
    const last = index === parts.length - 1;
    if (all.length <= (first || last ? keep : keep * 2)) return part;
    const head = all.slice(0, keep).join("");
    const tail = all.slice(-keep).join("");
    const text = first
      ? `… ${tail.trimStart()}`
      : last
        ? `${head.trimEnd()} …`
        : `${head.trimEnd()} … ${tail.trimStart()}`;
    return { kind: "same", text };
  });
}

export type Change =
  | { status: "same"; heading: string; after: Section }
  | { status: "added"; heading: string; after: Section }
  | { status: "removed"; heading: string; before: Section }
  | {
      status: "changed";
      heading: string;
      before: Section;
      after: Section;
      parts: Part[] | null;
    };

export const headingOf = (section: Section) =>
  [section.number, section.title].filter(Boolean).join(" ") ||
  "Untitled section";

/**
 * Section numbers can move between versions, so sections are matched by title and code.
 * Only the letters of a title count, as revisions also fix spacing and punctuation.
 */
function keyOf(section: Section) {
  const title = (section.title ?? "").toLowerCase().replace(/[^a-z]/g, "");
  return `${section.depth}|${section.loinc_code ?? ""}|${title}`;
}

/** Pairs the sections of two versions and says how each one changed. */
export function compareSections(before: Section[], after: Section[]): Change[] {
  // Repeated titles, such as several package labels, pair up in order.
  const waiting = new Map<string, Section[]>();
  for (const section of before) {
    const key = keyOf(section);
    waiting.set(key, [...(waiting.get(key) ?? []), section]);
  }
  const changes: Change[] = [];
  for (const section of after) {
    const old = waiting.get(keyOf(section))?.shift();
    const heading = headingOf(section);
    if (!old) changes.push({ status: "added", heading, after: section });
    else if (old.text === section.text)
      changes.push({ status: "same", heading, after: section });
    else
      changes.push({
        status: "changed",
        heading,
        before: old,
        after: section,
        parts: diffWords(old.text, section.text),
      });
  }
  for (const left of waiting.values()) {
    for (const section of left) {
      changes.push({
        status: "removed",
        heading: headingOf(section),
        before: section,
      });
    }
  }
  return changes;
}
