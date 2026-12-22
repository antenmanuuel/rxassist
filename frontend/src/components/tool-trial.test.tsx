import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import { reference } from "@/lib/mcp";

import { ToolTrial } from "./tool-trial";

const tool = (name: string) =>
  reference.tools.find((item) => item.name === name)!;

const reply = (body: object, status = 200) =>
  vi.fn().mockResolvedValue(Response.json(body, { status }));

afterEach(() => vi.unstubAllGlobals());

test("runs the call that is shown, and only when asked", async () => {
  const fetch = reply({ is_error: false, text: "2 stores", data: {} });
  vi.stubGlobal("fetch", fetch);
  render(<ToolTrial tool={tool("find_nearby_stores")} />);

  const zip = screen.getByLabelText("postal_code");
  await userEvent.clear(zip);
  await userEvent.type(zip, "10001");
  await userEvent.click(screen.getByLabelText("pharmacies_only"));
  expect(screen.getByText(/"postal_code": "10001"/)).toBeVisible();
  expect(fetch).not.toHaveBeenCalled();

  await userEvent.click(screen.getByRole("button", { name: "Run it" }));
  expect(await screen.findByText("2 stores")).toBeVisible();
  expect(JSON.parse(fetch.mock.calls[0]![1].body)).toEqual({
    name: "find_nearby_stores",
    arguments: { postal_code: "10001" },
  });

  // The old result goes away when the call changes.
  await userEvent.type(zip, "{Backspace}2");
  expect(screen.queryByText("2 stores")).toBeNull();
});

test("explains a refusal and a server that cannot be reached", async () => {
  vi.stubGlobal(
    "fetch",
    reply({
      is_error: true,
      text: "Error executing tool search_medications: Too many calls.",
      data: null,
    }),
  );
  render(<ToolTrial tool={tool("search_medications")} />);
  const run = screen.getByRole("button", { name: "Run it" });
  await userEvent.click(run);
  expect(await screen.findByText("Too many calls.")).toBeVisible();

  vi.stubGlobal("fetch", reply({ error: "" }, 503));
  await userEvent.click(run);
  expect(await screen.findByText(/could not be reached/)).toBeVisible();
});

test("a tool that sends names elsewhere cannot run here", () => {
  render(<ToolTrial tool={tool("resolve_medication")} />);
  expect(screen.queryByRole("button", { name: "Run it" })).toBeNull();
  expect(screen.getByLabelText("identifier")).toBeDisabled();
});
