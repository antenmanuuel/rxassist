import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { MedicationSearch } from "./medication-search";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("next/form", () => ({
  default: (props: React.ComponentProps<"form">) => <form {...props} />,
}));

const matches = [
  { rxcui: "6809", name: "metformin" },
  { rxcui: "1", name: "metoprolol" },
];
const fetchMock = vi.fn();

beforeEach(() => {
  fetchMock.mockImplementation(async () => Response.json(matches));
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

test("suggests medications and opens the one chosen with the keyboard", async () => {
  render(<MedicationSearch />);
  const input = screen.getByRole("combobox");

  await userEvent.type(input, "met");
  await screen.findByRole("option", { name: "metformin" });
  await userEvent.keyboard("{ArrowDown}{ArrowDown}{Enter}");

  expect(push).toHaveBeenCalledExactlyOnceWith("/medications/1");
  expect(screen.queryByRole("option")).toBeNull();
});

test("waits for a pause in typing before asking", async () => {
  render(<MedicationSearch />);

  await userEvent.type(screen.getByRole("combobox"), "met");
  await screen.findAllByRole("option");

  expect(fetchMock).toHaveBeenCalledOnce();
  expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/medications?search=met");
});

test("escape closes the suggestions and keeps the text", async () => {
  render(<MedicationSearch />);
  const input = screen.getByRole("combobox");

  await userEvent.type(input, "met");
  await screen.findAllByRole("option");
  await userEvent.keyboard("{Escape}");

  expect(screen.queryByRole("option")).toBeNull();
  expect(input).toHaveValue("met");
});

test("stays usable when suggestions fail", async () => {
  fetchMock.mockImplementation(async () => new Response(null, { status: 503 }));
  render(<MedicationSearch />);

  await userEvent.type(screen.getByRole("combobox"), "met");
  await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled());

  expect(screen.queryByText("No medication matches that")).toBeNull();
  expect(screen.getByRole("button", { name: "Search" })).toBeEnabled();
});
