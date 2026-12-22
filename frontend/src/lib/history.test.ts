import { renderHook } from "@testing-library/react";
import { act } from "react";
import { afterEach, expect, test } from "vitest";

import type { Answer } from "./answers";
import {
  filterEntries,
  localDate,
  MAX_ENTRIES,
  record,
  remove,
  removeAll,
  rename,
  saveAnswer,
  setEnabled,
  useHistory,
} from "./history";

afterEach(() => {
  setEnabled(false);
  localStorage.clear();
});

const current = () => renderHook(() => useHistory()).result;

test("nothing is kept until the reader turns it on", () => {
  record("Can metformin cause a rash?");
  expect(current().current).toEqual({ enabled: false, entries: [] });
  expect(localStorage.length).toBe(0);
});

test("questions are kept newest first, once each", () => {
  setEnabled(true);
  record("first", new Date("2026-12-20T10:00:00Z"));
  record("second", new Date("2026-12-20T11:00:00Z"));
  record("first", new Date("2026-12-20T12:00:00Z"));
  const { entries } = current().current;
  expect(entries.map((entry) => entry.question)).toEqual(["first", "second"]);
  expect(entries[0].askedAt).toBe("2026-12-20T12:00:00.000Z");
});

test("a written answer is kept with its question", () => {
  setEnabled(true);
  record("first");
  saveAnswer("first", { decision: "answer" } as Answer);
  expect(current().current.entries[0].answer?.decision).toBe("answer");
});

test("rename, delete, delete all and search", () => {
  setEnabled(true);
  record("Can metformin cause a rash?");
  record("Is lisinopril safe in pregnancy?");
  const [first, second] = current().current.entries;
  rename(second.id, "  Metformin rash  ");
  // An empty name keeps the old one.
  rename(first.id, " ");
  const entries = current().current.entries;
  expect(entries.map((entry) => entry.title)).toEqual([
    "Is lisinopril safe in pregnancy?",
    "Metformin rash",
  ]);
  expect(filterEntries(entries, "METFORMIN").map((e) => e.id)).toEqual([
    second.id,
  ]);
  act(() => remove(first.id));
  expect(current().current.entries).toHaveLength(1);
  removeAll();
  expect(current().current).toEqual({ enabled: true, entries: [] });
});

test("old and extra entries are dropped", () => {
  setEnabled(true);
  record("old", new Date(Date.now() - 31 * 24 * 60 * 60 * 1000));
  for (let index = 0; index < MAX_ENTRIES + 5; index++) record(`q${index}`);
  const { entries } = current().current;
  expect(entries).toHaveLength(MAX_ENTRIES);
  expect(entries.some((entry) => entry.question === "old")).toBe(false);
});

test("turning it off deletes everything", () => {
  setEnabled(true);
  record("first");
  setEnabled(false);
  expect(localStorage.length).toBe(0);
  setEnabled(true);
  expect(current().current.entries).toEqual([]);
});

test("dates are shown in the reader's time zone", () => {
  // 10 pm in Chicago is already the next day in UTC.
  const late = new Date(2026, 11, 21, 22, 0);
  expect(localDate(late.toISOString())).toBe("December 21, 2026");
});
