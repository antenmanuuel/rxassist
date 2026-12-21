import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { ConnectSetup } from "./connect-setup";

test("copies the command for the reader's own folder", async () => {
  const user = userEvent.setup();
  render(<ConnectSetup />);

  await user.type(screen.getByLabelText(/RxAssist folder/), "/my files/rx");
  await user.click(screen.getByRole("button", { name: "Copy command" }));

  expect(await navigator.clipboard.readText()).toBe(
    "claude mcp add --scope user rxassist -- uv run --directory '/my files/rx' rxassist-mcp",
  );
  expect(screen.getByRole("button", { name: "Copied" })).toBeVisible();
});

test("shows the configuration file for Claude Desktop", async () => {
  const user = userEvent.setup();
  render(<ConnectSetup />);

  await user.click(screen.getByRole("radio", { name: "Claude Desktop" }));

  expect(screen.getByText(/"mcpServers"/)).toBeVisible();
  expect(screen.queryByText(/claude mcp add/)).not.toBeInTheDocument();
});
