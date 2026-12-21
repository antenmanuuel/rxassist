import { toBlocks } from "@/lib/section-text";

/** Text copied from a label, with its tables. */
export function SectionText({ text }: { text: string }) {
  if (!text) return null;
  return toBlocks(text).map((block, index) =>
    block.kind === "text" ? (
      <p
        key={index}
        className="mt-3.5 text-lg leading-[1.7] [overflow-wrap:anywhere] whitespace-pre-line"
      >
        {block.text}
      </p>
    ) : (
      <Table key={index} rows={block.rows} />
    ),
  );
}

function Table({ rows }: { rows: string[][] }) {
  const width = Math.max(...rows.map((row) => row.length));
  return (
    <div
      role="region"
      aria-label="Table from the label"
      // Lets keyboard users scroll a wide table.
      tabIndex={0}
      className="mt-5 overflow-x-auto rounded-2xl ring-1 ring-line"
    >
      <table className="w-full text-left leading-normal">
        <tbody className="divide-y divide-line">
          {rows.map((row, index) => (
            <tr key={index} className={row.length < width ? "bg-soft" : ""}>
              {row.map((cell, column) => (
                <td
                  key={column}
                  colSpan={row.length < width ? width : undefined}
                  className="min-w-28 px-4 py-2.5 align-top"
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
