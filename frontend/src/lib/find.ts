/** Enough to step through; a search for "a" in a long label stops here. */
export const MAX_MATCHES = 500;

/** Every place the text appears under `root`, ignoring case, in reading order. */
export function findRanges(root: Node, query: string): Range[] {
  const needle = query.trim().toLowerCase();
  if (needle.length < 2) return [];
  const ranges: Range[] = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const text = node.textContent?.toLowerCase() ?? "";
    for (
      let at = text.indexOf(needle);
      at !== -1;
      at = text.indexOf(needle, at + needle.length)
    ) {
      const range = document.createRange();
      range.setStart(node, at);
      range.setEnd(node, at + needle.length);
      ranges.push(range);
      if (ranges.length === MAX_MATCHES) return ranges;
    }
  }
  return ranges;
}

/** Highlights are drawn by the browser, so the label text itself is never changed. */
export function highlight(ranges: Range[], current: number) {
  if (typeof CSS === "undefined" || !("highlights" in CSS)) return;
  CSS.highlights.delete("label-find");
  CSS.highlights.delete("label-find-current");
  if (ranges.length === 0) return;
  CSS.highlights.set(
    "label-find",
    new Highlight(...ranges.filter((_, index) => index !== current)),
  );
  if (ranges[current]) {
    CSS.highlights.set("label-find-current", new Highlight(ranges[current]));
  }
}
