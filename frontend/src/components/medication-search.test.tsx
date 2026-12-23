import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { MedicationSearch } from "./medication-search";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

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
  const [address, request] = fetchMock.mock.calls[0]!;
  expect(address).toBe("/api/medications");
  expect(JSON.parse(request.body)).toEqual({ search: "met" });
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

test("a question opens the label search and is never sent for suggestions", async () => {
  render(<MedicationSearch asks />);

  const input = screen.getByRole("combobox");
  await userEvent.click(input);
  await userEvent.paste("Is a rash normal?");
  await userEvent.keyboard("{Enter}");

  expect(push).toHaveBeenCalledExactlyOnceWith(
    "/search#Is%20a%20rash%20normal%3F",
  );
  expect(fetchMock).not.toHaveBeenCalled();
});

test("a complete medication name opens that medication", async () => {
  render(<MedicationSearch asks />);

  await userEvent.type(screen.getByRole("combobox"), "Metformin");
  await screen.findAllByRole("option");
  await userEvent.keyboard("{Enter}");

  expect(push).toHaveBeenCalledExactlyOnceWith("/medications/6809");
});

test("filtering keeps the text out of what a server receives", async () => {
  render(<MedicationSearch />);
  const input = screen.getByRole("combobox");
  // Before the page is ready, the browser would send a field that has a name.
  expect(input).not.toHaveAttribute("name");

  await userEvent.type(input, "itchy skin{Enter}");

  expect(window.location.hash).toBe("#itchy%20skin");
  expect(window.location.search).toBe("");
  expect(push).not.toHaveBeenCalled();
});

test("on the comparison page, a medication fills a slot", async () => {
  render(<MedicationSearch pickHref="/compare?pick=a&rxcui=" />);

  await userEvent.type(screen.getByRole("combobox"), "metformin");
  await screen.findAllByRole("option");
  // Enter picks the medication typed, instead of searching.
  await userEvent.keyboard("{Enter}");

  expect(push).toHaveBeenCalledExactlyOnceWith("/compare?pick=a&rxcui=6809");
});
