// @vitest-environment node
import { NextRequest } from "next/server";
import { unstable_doesMiddlewareMatch as runsOn } from "next/experimental/testing/server";
import { beforeEach, expect, test, vi } from "vitest";

import { getLabel, getMedication } from "@/lib/labels";

import { config, proxy } from "./proxy";

vi.mock("@/lib/labels", () => ({ getLabel: vi.fn(), getMedication: vi.fn() }));

const label = vi.mocked(getLabel);
const medication = vi.mocked(getMedication);
const visit = (path: string) =>
  proxy(new NextRequest(`http://localhost:3000${path}`));

beforeEach(() => {
  label.mockReset().mockResolvedValue(null);
  medication.mockReset().mockResolvedValue(null);
});

test.each(["/labels/unknown", "/labels/unknown/changes", "/medications/1"])(
  "%s is a 404 when it is not stored",
  async (path) => {
    const response = await visit(path);

    expect(response.status).toBe(404);
    expect(response.headers.get("x-middleware-rewrite")).toBeTruthy();
  },
);

test("a stored label and medication open as usual", async () => {
  label.mockResolvedValue({} as never);
  medication.mockResolvedValue({} as never);

  for (const path of ["/labels/known", "/medications/5640"]) {
    const response = await visit(path);
    expect(response.status).toBe(200);
    expect(response.headers.get("x-middleware-next")).toBe("1");
  }
});

test("a label is checked in the version that the page will show", async () => {
  await visit("/labels/known?version=7");
  await visit("/labels/known");
  // This page has no version in its address and ignores one.
  await visit("/labels/known/changes?version=7");

  expect(label.mock.calls).toEqual([
    ["known", 7],
    ["known", undefined],
    ["known", undefined],
  ]);
});

test("a failing API is left to the error page and is not a 404", async () => {
  label.mockRejectedValue(new Error("API returned 503"));

  const response = await visit("/labels/known");

  expect(response.status).toBe(200);
  expect(response.headers.get("x-middleware-next")).toBe("1");
});

test("only full page loads of a label or medication are checked", () => {
  const checked = (url: string, headers = {}) =>
    runsOn({ config, nextConfig: {}, url, headers });

  expect(checked("/labels/a")).toBe(true);
  expect(checked("/labels/a/changes")).toBe(true);
  expect(checked("/medications/1")).toBe(true);
  expect(checked("/medications")).toBe(false);
  expect(checked("/api/medications")).toBe(false);
  expect(checked("/labels/a", { rsc: "1" })).toBe(false);
});
