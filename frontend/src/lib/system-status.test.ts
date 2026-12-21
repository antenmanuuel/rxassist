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
  const body = { status: "ready", checks: { database: "ok" } };
  expect(await statusFor(Response.json(body))).toEqual({
    api: "running",
    database: "ok",
  });
});

test("reads which dependency failed from a 503", async () => {
  const body = { status: "not_ready", checks: { database: "unreachable" } };
  expect(await statusFor(Response.json(body, { status: 503 }))).toEqual({
    api: "running",
    database: "unreachable",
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
