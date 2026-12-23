"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";

import { MAX_QUESTION, searchPath } from "@/lib/search";

type Suggestion = { rxcui: string; name: string };

const DELAY_MS = 150;

// Medication names are short. Suggestions are no use for longer text.
const MAX_NAME_WORDS = 2;

export function MedicationSearch({
  defaultValue = "",
  compact = false,
  asks = false,
  pickHref,
}: {
  defaultValue?: string;
  compact?: boolean;
  /** Search inside the labels on Enter, instead of filtering medications. */
  asks?: boolean;
  /** Where a chosen medication leads, followed by its RxNorm code. Its page by default. */
  pickHref?: string;
}) {
  const router = useRouter();
  const id = useId();
  const [value, setValue] = useState(defaultValue);
  // null means there is nothing to show yet, unlike an empty list of matches.
  const [items, setItems] = useState<Suggestion[] | null>(null);
  const [active, setActive] = useState(-1);
  const pending = useRef<AbortController>(null);

  useEffect(() => () => pending.current?.abort(), []);

  async function suggest(text: string) {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setActive(-1);
    const words = text.trim().split(/\s+/);
    if (!text.trim() || (asks && words.length > MAX_NAME_WORDS)) {
      return setItems(null);
    }
    try {
      await new Promise((resolve) => setTimeout(resolve, DELAY_MS));
      if (controller.signal.aborted) return;
      const response = await fetch("/api/medications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ search: text.trim() }),
        signal: controller.signal,
      });
      const found: Suggestion[] | null = response.ok
        ? await response.json()
        : null;
      if (!controller.signal.aborted) setItems(found);
    } catch {
      // Suggestions are optional. Pressing Enter still runs the full search.
      if (!controller.signal.aborted) setItems(null);
    }
  }

  function close() {
    pending.current?.abort();
    setItems(null);
    setActive(-1);
  }

  function open(item: Suggestion) {
    close();
    setValue("");
    router.push(
      `${pickHref ?? "/medications/"}${encodeURIComponent(item.rxcui)}`,
    );
  }

  function submit(event: React.FormEvent) {
    const match = items?.find(
      (item) => item.name.toLowerCase() === value.trim().toLowerCase(),
    );
    if (pickHref) {
      // Only a medication can be chosen here: the one typed, or else the first suggestion.
      event.preventDefault();
      const chosen = match ?? items?.[0];
      if (chosen) open(chosen);
      return;
    }
    event.preventDefault();
    close();
    if (!asks) {
      // Only the part after "#" changes, so the filters stay and no server sees the text.
      window.location.hash = encodeURIComponent(value.trim());
      return;
    }
    if (match) return open(match);
    if (!value.trim()) return;
    if (window.location.pathname === "/search") {
      window.location.assign(searchPath(value));
    } else {
      router.push(searchPath(value));
    }
  }

  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === "Escape") return close();
    if (!items?.length) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      const from = active === -1 && step === -1 ? 0 : active;
      setActive((from + step + items.length) % items.length);
    }
    const chosen = items[active];
    if (event.key === "Enter" && chosen) {
      event.preventDefault();
      open(chosen);
    }
  }

  return (
    <form
      action="/medications"
      role="search"
      onSubmit={submit}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) close();
      }}
      className="relative w-full text-left"
    >
      <div
        className={`flex items-center rounded-full bg-field text-ink ring-1 ring-field-line focus-within:ring-2 focus-within:ring-accent ${
          compact ? "h-10 pr-1 pl-4" : "h-16 pr-2 pl-6 shadow-search"
        }`}
      >
        <input
          // Without a name, a form sent before the page is ready leaves the text out of the
          // address.
          type="search"
          value={value}
          onChange={(event) => {
            setValue(event.target.value);
            void suggest(event.target.value);
          }}
          onKeyDown={onKeyDown}
          role="combobox"
          aria-label={
            asks
              ? "Ask a question or enter a medication"
              : "Search medications by ingredient or brand"
          }
          aria-expanded={Boolean(items?.length)}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={
            active >= 0 ? `${id}-option-${active}` : undefined
          }
          placeholder={
            asks
              ? compact
                ? "Search the labels"
                : "Ask a question"
              : "Try metformin"
          }
          autoComplete="off"
          maxLength={asks ? MAX_QUESTION : 100}
          className={`mr-2 min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted ${
            compact ? "text-[0.9375rem]" : "text-xl"
          }`}
        />
        <button
          type="submit"
          aria-label="Search"
          className={`grid shrink-0 cursor-pointer place-items-center rounded-full bg-accent text-on-accent transition-transform hover:scale-105 active:scale-95 ${
            compact ? "size-8" : "size-12"
          }`}
        >
          <svg
            aria-hidden
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            className={compact ? "size-4" : "size-5"}
          >
            <circle cx="10.5" cy="10.5" r="6.5" />
            <path d="m15.5 15.5 5 5" />
          </svg>
        </button>
      </div>

      {items && (items.length > 0 || !asks) && (
        <div className="absolute inset-x-0 top-full z-20 mt-2 overflow-hidden rounded-3xl bg-field p-2 text-ink shadow-search ring-1 ring-field-line">
          {items.length === 0 && (
            <p className="px-4 py-3 text-muted">No medication matches that</p>
          )}
          <ul id={`${id}-list`} role="listbox" aria-label="Medications">
            {items.map((item, index) => (
              <li
                key={item.rxcui}
                id={`${id}-option-${index}`}
                role="option"
                aria-selected={index === active}
                onMouseEnter={() => setActive(index)}
                // Keep focus in the input, so the list stays open for the click.
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => open(item)}
                className="cursor-pointer rounded-2xl px-4 py-3 font-medium first-letter:uppercase aria-selected:bg-soft"
              >
                {item.name}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p role="status" className="sr-only">
        {items &&
          (items.length === 1 ? "1 suggestion" : `${items.length} suggestions`)}
      </p>
    </form>
  );
}
