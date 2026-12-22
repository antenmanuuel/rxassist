"use client";

import { useState } from "react";

/** Text to paste somewhere else, with a button that copies it. */
export function CopyBlock({
  text,
  label,
  spoken = false,
}: {
  text: string;
  label: string;
  /** Words for an assistant, and not a command or a file. */
  spoken?: boolean;
}) {
  // Remembers which text was copied, so that the button resets when it changes.
  const [copied, setCopied] = useState<string | null>(null);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(text);
    } catch {
      setCopied(null);
    }
  }

  return (
    <div
      className={`flex flex-col gap-3 rounded-2xl p-4 sm:flex-row sm:items-start sm:p-5 ${spoken ? "bg-tint text-ink" : "bg-ink text-white"}`}
    >
      {spoken ? (
        <p className="min-w-0 flex-1 py-0.5 text-lg leading-relaxed">{text}</p>
      ) : (
        <pre className="min-w-0 flex-1 py-1 font-mono text-[0.95rem] leading-relaxed [overflow-wrap:anywhere] whitespace-pre-wrap">
          {text}
        </pre>
      )}
      <button
        type="button"
        onClick={copy}
        aria-label={copied === text ? "Copied" : `Copy ${label}`}
        className="shrink-0 self-start rounded-full bg-white px-4 py-1.5 font-semibold text-ink hover:text-accent"
      >
        {copied === text ? "Copied" : "Copy"}
      </button>
    </div>
  );
}
