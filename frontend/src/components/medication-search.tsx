"use client";

import Form from "next/form";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";

type Suggestion = { rxcui: string; name: string };

const DELAY_MS = 150;

export function MedicationSearch({
  defaultValue = "",
  compact = false,
}: {
  defaultValue?: string;
  compact?: boolean;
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
    if (!text.trim()) return setItems(null);
    try {
      await new Promise((resolve) => setTimeout(resolve, DELAY_MS));
      if (controller.signal.aborted) return;
      const response = await fetch(
        `/api/medications?search=${encodeURIComponent(text.trim())}`,
        { signal: controller.signal },
      );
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
    router.push(`/medications/${item.rxcui}`);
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
    <Form
      action="/medications"
      role="search"
      onSubmit={close}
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
          name="search"
          type="search"
          value={value}
          onChange={(event) => {
            setValue(event.target.value);
            void suggest(event.target.value);
          }}
          onKeyDown={onKeyDown}
          role="combobox"
          aria-label="Search medications by ingredient or brand"
          aria-expanded={Boolean(items?.length)}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={
            active >= 0 ? `${id}-option-${active}` : undefined
          }
          placeholder={compact ? "Search medications" : "Try metformin"}
          autoComplete="off"
          maxLength={100}
          className={`min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted ${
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

      {items && (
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
    </Form>
  );
}
