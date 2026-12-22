/** JSON from a real call, in a box that scrolls instead of making the page long. */
export function JsonBlock({ label, text }: { label: string; text: string }) {
  return (
    <figure className="min-w-0">
      <figcaption className="mb-2 text-sm font-semibold text-muted">
        {label}
      </figcaption>
      <pre
        tabIndex={0}
        className="max-h-80 overflow-auto rounded-2xl bg-ink p-4 font-mono text-[0.85rem] leading-relaxed text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        {text}
      </pre>
    </figure>
  );
}

/** What a person sees when the tool runs, with the structured data one click away. */
export function ToolOutput({
  text,
  data,
  live = false,
}: {
  text: string;
  data: string;
  live?: boolean;
}) {
  return (
    <div className="grid min-w-0 gap-3">
      <figure className="min-w-0">
        <figcaption className="mb-2 text-sm font-semibold text-muted">
          {live
            ? "Live result, as an assistant sees it"
            : "What you and the assistant see (shortened)"}
        </figcaption>
        <pre
          tabIndex={0}
          className="max-h-80 overflow-auto rounded-2xl border border-line bg-white p-4 text-[0.95rem] leading-relaxed [overflow-wrap:anywhere] whitespace-pre-wrap text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          {text}
        </pre>
      </figure>
      <details>
        <summary className="cursor-pointer font-semibold text-accent">
          Structured data for programs
        </summary>
        <div className="mt-3">
          <JsonBlock
            label={`The same result as JSON${live ? "" : " (shortened)"}`}
            text={data}
          />
        </div>
      </details>
    </div>
  );
}
