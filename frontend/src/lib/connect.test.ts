import { expect, test } from "vitest";

import { claudeCodeCommand, claudeDesktopConfig } from "./connect";

test("a folder with spaces or quotes stays one argument", () => {
  expect(claudeCodeCommand("/a/rxassist")).toContain(
    "--directory /a/rxassist ",
  );
  expect(claudeCodeCommand("/my files/$(x)")).toContain(
    "--directory '/my files/$(x)' ",
  );
  expect(claudeCodeCommand("/it's")).toContain(String.raw`'/it'\''s'`);
});

test("the configuration is valid JSON for any folder", () => {
  const folder = 'C:\\My "files"\\rxassist';
  const { mcpServers } = JSON.parse(claudeDesktopConfig(folder));
  expect(mcpServers.rxassist.args).toEqual([
    "run",
    "--directory",
    folder,
    "rxassist-mcp",
  ]);
});
