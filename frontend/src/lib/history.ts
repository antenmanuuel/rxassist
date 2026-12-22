"use client";

import { useSyncExternalStore } from "react";

import type { Answer } from "./answers";

/**
 * Questions asked, kept only in this browser and only if the reader turns it on.
 *
 * Questions about medications can be about someone's health, so nothing here is ever sent
 * to the server. Turning the history off deletes it, and old entries expire.
 */
export type Entry = {
  id: string;
  question: string;
  title: string;
  askedAt: string;
  /** The checked answer, if one was written, so it can be read again without paying. */
  answer?: Answer;
  answeredAt?: string;
};

export type History = { enabled: boolean; entries: Entry[] };

const KEY = "rxassist.history.v1";
export const MAX_ENTRIES = 50;
export const MAX_AGE_DAYS = 30;
const DAY_MS = 24 * 60 * 60 * 1000;
const EMPTY: History = { enabled: false, entries: [] };

const listeners = new Set<() => void>();
let cached: { raw: string | null; value: History } | null = null;

function read(): History {
  let raw: string | null = null;
  try {
    raw = window.localStorage.getItem(KEY);
  } catch {
    // Storage can be blocked. The history is then simply off.
  }
  if (cached && cached.raw === raw) return cached.value;
  let value = EMPTY;
  try {
    const parsed = raw ? (JSON.parse(raw) as History) : EMPTY;
    const oldest = Date.now() - MAX_AGE_DAYS * DAY_MS;
    value = {
      enabled: parsed.enabled === true,
      entries: (parsed.entries ?? []).filter(
        (entry) => Date.parse(entry.askedAt) >= oldest,
      ),
    };
  } catch {
    value = EMPTY;
  }
  cached = { raw, value };
  return value;
}

function write(next: History) {
  try {
    if (!next.enabled) window.localStorage.removeItem(KEY);
    else window.localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    // Full or blocked storage: the history stays as it was.
  }
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  // Another tab changed it.
  window.addEventListener("storage", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

export const useHistory = () =>
  useSyncExternalStore(subscribe, read, () => EMPTY);

/** Turning it off deletes every entry. */
export function setEnabled(enabled: boolean) {
  write(enabled ? { ...read(), enabled } : EMPTY);
}

/** Puts the question first. Does nothing while the history is off. */
export function record(question: string, now = new Date()) {
  const history = read();
  if (!history.enabled || !question.trim()) return;
  const same = history.entries.find((entry) => entry.question === question);
  const entry: Entry = same
    ? { ...same, askedAt: now.toISOString() }
    : {
        id: crypto.randomUUID(),
        question,
        title: question,
        askedAt: now.toISOString(),
      };
  write({
    ...history,
    entries: [
      entry,
      ...history.entries.filter((item) => item.id !== entry.id),
    ].slice(0, MAX_ENTRIES),
  });
}

export function saveAnswer(question: string, answer: Answer, now = new Date()) {
  const history = read();
  if (!history.enabled) return;
  write({
    ...history,
    entries: history.entries.map((entry) =>
      entry.question === question
        ? { ...entry, answer, answeredAt: now.toISOString() }
        : entry,
    ),
  });
}

export function rename(id: string, title: string) {
  const history = read();
  const clean = title.trim().slice(0, 200);
  if (!clean) return;
  write({
    ...history,
    entries: history.entries.map((entry) =>
      entry.id === id ? { ...entry, title: clean } : entry,
    ),
  });
}

export function remove(id: string) {
  const history = read();
  write({
    ...history,
    entries: history.entries.filter((entry) => entry.id !== id),
  });
}

export function removeAll() {
  const history = read();
  write({ ...history, entries: [] });
}

/** Matches the title or the question, ignoring case. */
export function filterEntries(entries: Entry[], search: string) {
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  return entries.filter((entry) => {
    const text = `${entry.title} ${entry.question}`.toLowerCase();
    return words.every((word) => text.includes(word));
  });
}

/** When something was saved, as a date in the reader's own time zone. */
export const localDate = (iso: string) =>
  new Intl.DateTimeFormat("en-US", { dateStyle: "long" }).format(new Date(iso));
