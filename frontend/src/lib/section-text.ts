export type Block =
  { kind: "text"; text: string } | { kind: "table"; rows: string[][] };

const SEPARATOR = " | ";

/**
 * Splits section text into paragraphs and tables.
 *
 * Labels merge table cells, and the stored text does not say which. A row with fewer
 * cells than the widest row is therefore kept as one cell across the table, so a value
 * is never shown under the wrong column.
 */
export function toBlocks(text: string): Block[] {
  return text.split("\n\n").flatMap((part): Block[] => {
    const lines = part.split("\n");
    const isRow = (line: string) => line.includes(SEPARATOR);
    if (lines.filter(isRow).length < 2) return [{ kind: "text", text: part }];

    const first = lines.findIndex(isRow);
    const caption = lines.slice(0, first).join("\n");
    const cells = lines.slice(first).map((line) => line.split(SEPARATOR));
    const width = Math.max(...cells.map((row) => row.length));
    const rows = cells.map((row) =>
      row.length === width ? row : [row.filter(Boolean).join(SEPARATOR)],
    );
    return [
      ...(caption ? [{ kind: "text" as const, text: caption }] : []),
      { kind: "table", rows },
    ];
  });
}
