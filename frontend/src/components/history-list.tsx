"use client";

import Link from "next/link";
import { useId, useState } from "react";

import {
  type Entry,
  filterEntries,
  localDate,
  MAX_AGE_DAYS,
  remove,
  removeAll,
  rename,
  setEnabled,
  useHistory,
} from "@/lib/history";
import { searchPath } from "@/lib/search";

export function HistoryList() {
  const { enabled, entries } = useHistory();
  const [search, setSearch] = useState("");
  const shown = filterEntries(entries, search);
  const switchId = useId();

  return (
    <>
      <div className="mt-10 flex max-w-3xl items-start gap-4 rounded-3xl bg-soft p-6">
        <input
          id={switchId}
          type="checkbox"
          role="switch"
          checked={enabled}
          onChange={(event) => setEnabled(event.target.checked)}
          aria-describedby={`${switchId}-about`}
          className="mt-1 size-6 shrink-0 cursor-pointer accent-accent"
        />
        <label htmlFor={switchId} className="cursor-pointer">
          <span className="block text-xl font-bold">
            Keep my questions in this browser
          </span>
          <span id={`${switchId}-about`} className="mt-1 block text-muted">
            Questions and written answers stay on this device and are never sent
            to RxAssist. They are deleted after {MAX_AGE_DAYS} days, and turning
            this off deletes them now. Anyone using this browser can see them.
          </span>
        </label>
      </div>

      {enabled && entries.length === 0 && (
        <p className="mt-10 text-lg text-muted">
          Nothing yet.{" "}
          <Link href="/search" className="font-semibold text-accent">
            Ask a question
          </Link>{" "}
          and it appears here.
        </p>
      )}

      {entries.length > 0 && (
        <>
          <div className="mt-10 flex flex-wrap items-center justify-between gap-4">
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              aria-label="Search your questions"
              placeholder="Search your questions"
              className="h-12 w-full max-w-md rounded-full bg-field px-5 ring-1 ring-field-line outline-none focus:ring-2 focus:ring-accent"
            />
            <button
              type="button"
              onClick={() => {
                if (window.confirm("Delete every question in this browser?")) {
                  removeAll();
                }
              }}
              className="cursor-pointer font-semibold text-problem hover:underline"
            >
              Delete all
            </button>
          </div>
          {shown.length === 0 ? (
            <p className="mt-8 text-lg text-muted">No question matches that.</p>
          ) : (
            <ul className="mt-6 divide-y divide-line border-y border-line">
              {shown.map((entry) => (
                <HistoryItem key={entry.id} entry={entry} />
              ))}
            </ul>
          )}
        </>
      )}
    </>
  );
}

function HistoryItem({ entry }: { entry: Entry }) {
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(entry.title);

  return (
    <li className="flex flex-wrap items-center gap-x-6 gap-y-2 py-5">
      <div className="min-w-0 flex-1 basis-72">
        {editing ? (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              rename(entry.id, title);
              setEditing(false);
            }}
            className="flex gap-2"
          >
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              aria-label="New name"
              maxLength={200}
              autoFocus
              className="h-11 min-w-0 flex-1 rounded-full bg-field px-4 ring-1 ring-field-line outline-none focus:ring-2 focus:ring-accent"
            />
            <button
              type="submit"
              className="cursor-pointer rounded-full bg-accent px-5 font-semibold text-on-accent"
            >
              Save
            </button>
          </form>
        ) : (
          <Link
            href={searchPath(entry.question)}
            className="text-xl font-bold [overflow-wrap:anywhere] hover:text-accent"
          >
            {entry.title}
          </Link>
        )}
        <p className="mt-1 text-muted">
          {localDate(entry.askedAt)}
          {entry.answer && ", with a written answer"}
          {entry.title !== entry.question && (
            <span className="block [overflow-wrap:anywhere]">
              {entry.question}
            </span>
          )}
        </p>
      </div>
      <div className="flex gap-5 font-semibold">
        {!editing && (
          <button
            type="button"
            aria-label={`Rename ${entry.title}`}
            onClick={() => {
              setTitle(entry.title);
              setEditing(true);
            }}
            className="cursor-pointer text-accent hover:underline"
          >
            Rename
          </button>
        )}
        <button
          type="button"
          aria-label={`Delete ${entry.title}`}
          onClick={() => remove(entry.id)}
          className="cursor-pointer text-problem hover:underline"
        >
          Delete
        </button>
      </div>
    </li>
  );
}
