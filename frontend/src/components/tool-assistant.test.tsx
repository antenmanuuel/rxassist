import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { AssistantAnswer, AssistantStreamEvent } from "@/lib/assistant";

import { ToolAssistant } from "./tool-assistant";

const gpt = Promise.resolve({ assistant: "GPT", company: "OpenAI" });

const result: AssistantAnswer = {
  type: "assistant_answer",
  need: "nothing",
  answer: {
    type: "answer",
    decision: "answer",
    statements: [
      {
        text: "Keep it dry.",
        ingredients: [],
        brand: null,
        citations: [
          { source: 1, quote: "Keep it dry.", start_offset: 0, end_offset: 12 },
        ],
      },
    ],
    sources: [
      {
        number: 1,
        set_id: "abc",
        version: 2,
        label_title: "Alpha",
        manufacturer: "Example Labs",
        section_position: 3,
        headings: "STORAGE",
      },
    ],
    removed: 0,
    fully_answered: true,
    medications: [],
    complete: true,
    model: "test",
  },
  stores: [
    {
      chain: "CVS",
      name: "CVS Pharmacy",
      address: "1 S State St, Chicago, IL 60603",
      phone: null,
      website: null,
      miles: 0.1,
    },
  ],
  histories: [
    { set_id: "abc", versions: [{ version: 2, effective_date: "2026-01-01" }] },
  ],
  danger_signs: [],
};
const fetchMock = vi.fn();

const stream = (...events: AssistantStreamEvent[]) =>
  new Response(
    events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join(""),
  );

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function ask(question = "Compare them near 60603") {
  render(<ToolAssistant writer={gpt} />);
  await userEvent.type(screen.getByLabelText("Your question"), question);
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
}

test("an example fills the question and costs nothing yet", async () => {
  render(<ToolAssistant writer={gpt} />);
  await userEvent.click(screen.getByRole("button", { name: /Jantoven/ }));

  expect(screen.getByLabelText("Your question")).toHaveProperty(
    "value",
    expect.stringContaining("Jantoven"),
  );
  expect(fetchMock).not.toHaveBeenCalled();
});

test("shows the chosen steps, the quoted answer, versions and stores", async () => {
  fetchMock.mockResolvedValue(
    stream(
      {
        type: "tool_started",
        id: "1",
        name: "compare_drug_labels",
        arguments: { set_ids: ["a", "b"], topic: "do_not_use" },
      },
      { type: "tool_finished", id: "1", ok: true },
      {
        type: "tool_started",
        id: "2",
        name: "find_nearby_stores",
        arguments: { postal_code: "60603" },
      },
      { type: "tool_finished", id: "2", ok: false },
      result,
    ),
  );
  await ask();

  await screen.findByText("Keep it dry.");
  screen.getByText("Compare do not use in 2 labels");
  screen.getByText("Find stores near 60603");
  screen.getByText(/did not work/);
  screen.getByText("CVS Pharmacy");
  screen.getByText(/January 1, 2026/);
});

test("an emergency shows who to call, not an answer", async () => {
  fetchMock.mockImplementation((path: string) =>
    Promise.resolve(
      path === "/api/assistant"
        ? stream({
            ...result,
            need: "emergency",
            answer: {
              ...result.answer,
              decision: "personal_advice",
              statements: [],
            },
          })
        : Response.json({
            need: "emergency",
            symptoms: [],
            options: [],
            danger_signs: [],
          }),
    ),
  );
  await ask("I have chest pain");

  await screen.findByText("This may need help right now");
  screen.getByRole("link", { name: "911" });
});

test("says why there is no answer", async () => {
  fetchMock.mockResolvedValue(
    stream({ type: "failed", reason: "spending_limit" }),
  );
  await ask();
  await screen.findByText(/budget for written answers is used up/);
});

test("says when a visitor reached the limit", async () => {
  fetchMock.mockResolvedValue(new Response("", { status: 429 }));
  await ask();
  await screen.findByText(/several questions in a short time/);
});

test("says which company receives the question", async () => {
  render(<ToolAssistant writer={gpt} />);
  expect(
    await screen.findByText(/Your question goes to GPT, made by OpenAI/),
  ).toBeInTheDocument();
});
