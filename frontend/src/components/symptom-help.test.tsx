import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import { SymptomHelp } from "./symptom-help";

function show(answer: () => Response) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => answer()),
  );
  render(
    <SymptomHelp question="a question" assistant="AI assistant">
      Usual results
    </SymptomHelp>,
  );
}
afterEach(() => vi.unstubAllGlobals());

const option = {
  ingredients: ["ibuprofen"],
  products: [
    { set_id: "a", version: 2, title: "Advil", manufacturer: "Haleon" },
    { set_id: "b", version: 1, title: "Ibuprofen", manufacturer: "CVS" },
  ],
  uses: "relieves headache",
  do_not_use: "right before heart surgery",
  ask_before_use: null,
  warnings: "Allergy alert: may cause hives",
};

test("products come with a warning, the label text and stores", async () => {
  show(() =>
    Response.json({
      need: "options",
      symptoms: ["headache"],
      options: [option],
      danger_signs: [
        {
          text: "frequent chest pain",
          label_title: "Advil",
          set_id: "a",
          version: 2,
          section_position: 7,
        },
      ],
    }),
  );

  expect(
    await screen.findByText(/Talk to a doctor or pharmacist before you take/),
  ).toBeVisible();
  expect(screen.getByText("right before heart surgery")).toBeInTheDocument();
  expect(
    screen.getByText("Allergy alert: may cause hives"),
  ).toBeInTheDocument();
  // Serious signs show without a click, with their source.
  expect(screen.getByText("frequent chest pain")).toBeVisible();
  expect(
    screen
      .getAllByRole("link", { name: "Advil" })
      .map((link) => link.getAttribute("href")),
  ).toContain("/labels/a?version=2#section-7");
  expect(screen.getByRole("link", { name: "911" })).toBeVisible();
  // Three stores for the name brand, and only CVS for its own.
  expect(screen.getAllByText(/^Check stock/)).toHaveLength(4);

  expect(screen.getByText("AI assistant")).toBeVisible();
  expect(screen.queryByText("Usual results")).toBeNull();
  await userEvent.click(
    screen.getByRole("button", { name: "Search all labels for these words" }),
  );
  expect(screen.getByText("Usual results")).toBeVisible();
});

test("an emergency replaces everything else", async () => {
  show(() => Response.json({ need: "emergency", symptoms: [], options: [] }));

  expect(await screen.findByRole("alert")).toHaveTextContent("Call 911");
  expect(screen.queryByText("AI assistant")).toBeNull();
  expect(screen.queryByText("Usual results")).toBeNull();
});

test("a pregnant reader is sent to a pharmacist", async () => {
  show(() =>
    Response.json({ need: "ask_first", symptoms: ["headache"], options: [] }),
  );
  expect(
    await screen.findByText("Ask a pharmacist or doctor first"),
  ).toBeVisible();
});

test("the usual results still show when the check fails", async () => {
  show(() => new Response(null, { status: 503 }));
  expect(await screen.findByText(/Usual results/)).toHaveTextContent(
    "AI assistant",
  );
});

test("an amount without a medicine asks for the name and shows no results", async () => {
  show(() =>
    Response.json({
      need: "which_medicine",
      symptoms: [],
      options: [],
      danger_signs: [],
    }),
  );

  expect(
    await screen.findByRole("heading", { name: "Which medicine?" }),
  ).toBeVisible();
  expect(screen.queryByText("AI assistant")).not.toBeInTheDocument();
  expect(screen.queryByText("Usual results")).not.toBeInTheDocument();
});
