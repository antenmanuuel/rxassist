import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { MedicationList } from "./medication-list";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

const medication = (name: string) => ({
  rxcui: name,
  name,
  label_count: 1,
  categories: ["otc" as const],
  brands: [],
});
const everything = { items: [medication("alpha")], total: 1 };
const fetchMock = vi.fn();

beforeEach(() => vi.stubGlobal("fetch", fetchMock));
afterEach(() => {
  window.location.hash = "";
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

const show = () =>
  render(
    <MedicationList
      everything={everything}
      filters={{ category: "otc" }}
      manufacturers={[]}
    />,
  );

test("without a search, the list from the server is shown", () => {
  show();
  expect(screen.getByText("alpha")).toBeVisible();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("the text after # is sent in the body, with the filters", async () => {
  window.location.hash = "#my%20rash";
  fetchMock.mockResolvedValue(
    Response.json({ items: [medication("beta")], total: 1 }),
  );
  show();

  expect(await screen.findByText("beta")).toBeVisible();
  expect(screen.queryByText("alpha")).toBeNull();
  const [address, request] = fetchMock.mock.calls[0]!;
  expect(address).toBe("/api/medications/list");
  expect(JSON.parse(request.body)).toEqual({
    search: "my rash",
    filters: { type: "otc" },
  });
});

test("a failed search says so instead of showing an empty list", async () => {
  window.location.hash = "#beta";
  fetchMock.mockResolvedValue(new Response(null, { status: 503 }));
  show();
  expect(await screen.findByText(/did not work/)).toBeVisible();
});
