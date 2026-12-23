import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { Answer, AnswerStreamEvent } from "@/lib/answers";

import type { Writer } from "@/lib/writer";

import { WrittenAnswer } from "./written-answer";

const claude = Promise.resolve({ assistant: "Claude", company: "Anthropic" });

const answer: Answer = {
  type: "answer",
  decision: "answer",
  statements: [
    {
      text: "It can cause a rash.",
      ingredients: [] as string[],
      brand: null as string | null,
      citations: [
        {
          source: 1,
          quote: "May cause a rash.",
          start_offset: 0,
          end_offset: 17,
        },
      ],
    },
  ],
  sources: [
    {
      number: 1,
      set_id: "abc",
      version: 3,
      label_title: "Alpha",
      manufacturer: "Example Labs",
      section_position: 7,
      headings: "5 WARNINGS",
    },
  ],
  removed: 0,
  fully_answered: true,
  medications: [],
  complete: true,
  model: "test",
};
const fetchMock = vi.fn();

/** Sends the events in small pieces, as a network can. */
function stream(...events: AnswerStreamEvent[]) {
  const text = `: ping\n\n${events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join("")}`;
  const bytes = new TextEncoder().encode(text);
  return new Response(
    new ReadableStream({
      start(controller) {
        for (let at = 0; at < bytes.length; at += 7)
          controller.enqueue(bytes.slice(at, at + 7));
        controller.close();
      },
    }),
  );
}

async function write(...events: AnswerStreamEvent[]) {
  fetchMock.mockImplementation(async () => stream(...events));
  render(<WrittenAnswer question="rash?" matchMedication writer={claude} />);
  await userEvent.click(
    screen.getByRole("button", { name: "Write an answer" }),
  );
}

beforeEach(() => vi.stubGlobal("fetch", fetchMock));
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

test("nothing is written, or paid for, until the reader asks", () => {
  render(<WrittenAnswer question="rash?" matchMedication writer={claude} />);
  expect(fetchMock).not.toHaveBeenCalled();
});

test("a source number shows the label's words and where they are", async () => {
  await write({ type: "progress", stage: "writing" }, answer);

  expect(await screen.findByText("It can cause a rash.")).toBeVisible();
  expect(screen.queryByText("May cause a rash.")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Source 1" }));
  expect(screen.getByText("May cause a rash.")).toBeVisible();
  expect(
    screen.getByRole("link", { name: "Read this section in the label" }),
  ).toHaveAttribute("href", "/labels/abc?version=3#section-7");
});

test("says when sentences were removed or a part stays open", async () => {
  await write({ ...answer, removed: 2, fully_answered: false });
  expect(await screen.findByText(/^2 sentences were left out/)).toBeVisible();
  expect(screen.getByText(/only part of the question/)).toBeVisible();
});

test("personal questions go to a professional", async () => {
  await write({
    ...answer,
    decision: "personal_advice",
    statements: [],
    sources: [],
  });
  expect(await screen.findByText(/doctor or pharmacist/)).toBeVisible();
});

test("says when a visitor reached the limit", async () => {
  fetchMock.mockResolvedValue(new Response("", { status: 429 }));
  render(
    <WrittenAnswer
      question="Is there a rash?"
      matchMedication
      writer={claude}
    />,
  );
  await userEvent.click(screen.getByRole("button"));
  expect(await screen.findByText(/several questions in a short/)).toBeVisible();
});

test("a failure can be repeated, but not when the budget is used up", async () => {
  await write({ type: "failed", reason: "model_unavailable" });
  await userEvent.click(
    await screen.findByRole("button", { name: "Try again" }),
  );
  expect(fetchMock).toHaveBeenCalledTimes(2);

  fetchMock.mockImplementation(async () =>
    stream({ type: "failed", reason: "spending_limit" }),
  );
  await userEvent.click(
    await screen.findByRole("button", { name: "Try again" }),
  );
  expect(await screen.findByText(/budget/)).toBeVisible();
  expect(screen.queryByRole("button")).toBeNull();
});

test("a connection that ends early is a failure, not an answer", async () => {
  await write({ type: "progress", stage: "writing" });
  expect(await screen.findByText(/can’t be reached/)).toBeVisible();
});

test("stopping cancels the request", async () => {
  let signal: AbortSignal | undefined;
  fetchMock.mockImplementation((_: string, request: RequestInit) => {
    signal = request.signal ?? undefined;
    return new Promise(() => {});
  });
  render(<WrittenAnswer question="rash?" matchMedication writer={claude} />);
  await userEvent.click(
    screen.getByRole("button", { name: "Write an answer" }),
  );
  await userEvent.click(screen.getByRole("button", { name: "Stop" }));
  expect(signal?.aborted).toBe(true);
  expect(screen.getByRole("button", { name: "Write an answer" })).toBeVisible();
});

test("a statement about one product shows which one, and that more warnings exist", async () => {
  await write({
    ...answer,
    statements: [
      {
        ...answer.statements[0]!,
        ingredients: ["aspirin", "caffeine"],
        brand: "Excedrin",
      },
    ],
  });
  expect(
    await screen.findByRole("heading", { name: /^Aspirin and caffeine/ }),
  ).toBeVisible();
  expect(screen.getByText(/such as Excedrin/)).toBeVisible();
  expect(screen.getByText(/not all the warnings/)).toBeVisible();
});

test("names the AI that writes", async () => {
  const gemini = Promise.resolve({ assistant: "Gemini", company: "Google" });
  await act(async () => {
    render(<WrittenAnswer question="rash?" matchMedication writer={gemini} />);
  });
  expect(screen.getByText("Have Gemini explain it")).toBeInTheDocument();
});

test("does not wait for the name of the AI", () => {
  const pending = new Promise<Writer | null>(() => {});
  render(<WrittenAnswer question="rash?" matchMedication writer={pending} />);
  expect(screen.getByText("Have an AI explain it")).toBeInTheDocument();
  expect(screen.getByRole("button")).toBeEnabled();
});
