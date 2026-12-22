// @vitest-environment node
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  vi.resetModules();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockReset();
});

async function statusFor(response: Response | Error) {
  if (response instanceof Error) fetchMock.mockRejectedValue(response);
  else fetchMock.mockResolvedValue(response);
  const { getSystemStatus } = await import("./system-status");
  return getSystemStatus();
}

test("reports a connected database", async () => {
  const body = {
    status: "ready",
    checks: { database: "ok", word_search: "ok", cache: "ok" },
    cache_use: { hits: 3, misses: 1 },
  };
  expect(await statusFor(Response.json(body))).toEqual({
    api: "running",
    database: "ok",
    wordSearch: true,
    cache: { hits: 3, misses: 1 },
  });
});

test("reads which dependency failed from a 503", async () => {
  const body = {
    status: "not_ready",
    checks: { database: "unreachable", word_search: "unavailable" },
  };
  expect(await statusFor(Response.json(body, { status: 503 }))).toEqual({
    api: "running",
    database: "unreachable",
    wordSearch: false,
    cache: null,
  });
});

test.each([
  ["the API is down", new TypeError("fetch failed")],
  [
    "the API returns an unexpected error",
    new Response("oops", { status: 500 }),
  ],
])("is unavailable when %s", async (_, response) => {
  expect(await statusFor(response)).toEqual({ api: "unavailable" });
});
