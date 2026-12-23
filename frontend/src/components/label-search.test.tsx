import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { LabelSearch } from "./label-search";

const unknown = Promise.resolve(null);

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
// Has its own tests.
vi.mock("./symptom-help", () => ({
  SymptomHelp: ({
    assistant,
    children,
  }: Record<"assistant" | "children", React.ReactNode>) => (
    <>
      {assistant}
      {children}
    </>
  ),
}));
vi.mock("next/form", () => ({
  default: (props: React.ComponentProps<"form">) => <form {...props} />,
}));

const passage = {
  set_id: "abc",
  version: 3,
  category: "otc",
  label_title: "Alpha",
  manufacturer: "Example Labs",
  section_position: 7,
  headings: "5 WARNINGS",
  text: "May cause a rash.",
  start_offset: 0,
  end_offset: 17,
  score: 0.8,
};
const results = {
  method: "reranked",
  medications: [],
  complete: true,
  items: [passage],
};
const fetchMock = vi.fn();

function ask(question: string) {
  act(() => {
    window.location.hash = encodeURIComponent(question);
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });
}

beforeEach(() => {
  fetchMock.mockImplementation(async () => Response.json(results));
  vi.stubGlobal("fetch", fetchMock);
  window.location.hash = "";
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

test("shows the passage and links to its exact place in the label", async () => {
  render(<LabelSearch writer={unknown} />);
  ask("Is 5% of it a rash?");

  expect(await screen.findByText("May cause a rash.")).toBeVisible();
  expect(
    screen.getByRole("link", { name: "Read this section in the label" }),
  ).toHaveAttribute("href", "/labels/abc?version=3#section-7");
  const [address, request] = fetchMock.mock.calls[0]!;
  expect(address).toBe("/api/search");
  expect(JSON.parse(request.body)).toEqual({
    question: "Is 5% of it a rash?",
    method: "reranked",
    matchMedication: true,
  });
});

test("searches again when the way to match changes", async () => {
  render(<LabelSearch writer={unknown} />);
  ask("rash");
  await screen.findByText("May cause a rash.");
  fetchMock.mockImplementation(async () =>
    Response.json({ ...results, items: [] }),
  );

  await userEvent.click(screen.getByLabelText("Exact words"));

  expect(await screen.findByText(/No label here uses/)).toBeVisible();
  expect(screen.queryByText("May cause a rash.")).toBeNull();
});

test("a failed search can be repeated", async () => {
  fetchMock.mockImplementationOnce(
    async () => new Response(null, { status: 503 }),
  );
  render(<LabelSearch writer={unknown} />);
  ask("rash");

  await userEvent.click(
    await screen.findByRole("button", { name: "Search again" }),
  );

  expect(await screen.findByText("May cause a rash.")).toBeVisible();
});

test("a damaged address shows the examples", () => {
  window.location.hash = "%E0%A4%A";
  render(<LabelSearch writer={unknown} />);

  expect(screen.getByText("Try one of these")).toBeVisible();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("says when only some labels were searched, and can search them all", async () => {
  fetchMock.mockImplementationOnce(async () =>
    Response.json({ ...results, medications: ["metformin", "warfarin"] }),
  );
  render(<LabelSearch writer={unknown} />);
  ask("metformin or warfarin?");
  expect(await screen.findByText("metformin and warfarin")).toBeVisible();

  await userEvent.click(
    screen.getByRole("button", { name: "Search all labels" }),
  );
  await vi.waitFor(() =>
    expect(screen.queryByText("metformin and warfarin")).toBeNull(),
  );

  expect(JSON.parse(fetchMock.mock.lastCall![1].body).matchMedication).toBe(
    false,
  );
});

test("says when part of the search was unavailable", async () => {
  fetchMock.mockImplementation(async () =>
    Response.json({ ...results, complete: false }),
  );
  render(<LabelSearch writer={unknown} />);
  ask("rash");

  expect(await screen.findByText(/Part of the search/)).toBeVisible();
});
