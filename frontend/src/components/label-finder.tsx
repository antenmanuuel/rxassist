"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { findRanges, highlight, MAX_MATCHES } from "@/lib/find";

/** Finds words in the label text shown under the element with `targetId`. */
export function LabelFinder({ targetId }: { targetId: string }) {
  const [query, setQuery] = useState("");
  const [current, setCurrent] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  const ranges = useMemo(() => {
    const target =
      typeof document === "undefined"
        ? null
        : document.getElementById(targetId);
    return target ? findRanges(target, query) : [];
  }, [query, targetId]);

  useEffect(() => {
    highlight(ranges, current);
    const range = ranges[current];
    if (range) {
      const box = range.getBoundingClientRect();
      // Keep the match clear of the sticky header and this bar.
      if (box.top < 160 || box.bottom > window.innerHeight - 40) {
        // An absolute target stays right while an earlier smooth scroll is still moving.
        window.scrollTo({
          top: window.scrollY + box.top - window.innerHeight / 3,
        });
      }
    }
  }, [ranges, current]);

  useEffect(() => () => highlight([], 0), []);

  function step(by: number) {
    if (ranges.length === 0) return;
    setCurrent((current + by + ranges.length) % ranges.length);
  }

  const status =
    query.trim().length < 2
      ? ""
      : ranges.length === 0
        ? "No matches"
        : `${current + 1} of ${ranges.length}${ranges.length === MAX_MATCHES ? "+" : ""}`;

  return (
    <div
      role="search"
      aria-label="Find in this label"
      className="sticky top-[4.75rem] z-20 mb-8 flex max-w-[48rem] items-center gap-2 rounded-full bg-field p-1.5 pl-5 shadow-search ring-1 ring-field-line"
    >
      <input
        ref={input}
        type="search"
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setCurrent(0);
        }}
        onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            step(event.shiftKey ? -1 : 1);
          }
        }}
        aria-label="Find in this label"
        placeholder="Find in this label"
        maxLength={100}
        className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted"
      />
      <span
        role="status"
        className="shrink-0 text-sm whitespace-nowrap text-muted tabular-nums"
      >
        {status}
      </span>
      {(["Previous match", "Next match"] as const).map((name, index) => (
        <button
          key={name}
          type="button"
          aria-label={name}
          disabled={ranges.length === 0}
          onClick={() => {
            step(index === 0 ? -1 : 1);
            input.current?.focus();
          }}
          className="grid size-9 shrink-0 cursor-pointer place-items-center rounded-full bg-soft hover:bg-line disabled:cursor-default disabled:opacity-40"
        >
          <svg
            aria-hidden
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="size-4"
          >
            <path d={index === 0 ? "m6 15 6-6 6 6" : "m6 9 6 6 6-6"} />
          </svg>
        </button>
      ))}
    </div>
  );
}
