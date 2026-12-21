export const EXAMPLE_FOLDER = "/path/to/rxassist";

function shellQuote(value: string) {
  return /^[\w@%+=:,./-]+$/.test(value)
    ? value
    : `'${value.replaceAll("'", `'\\''`)}'`;
}

/** Adds RxAssist to Claude Code in every folder. */
export function claudeCodeCommand(folder: string) {
  return `claude mcp add --scope user rxassist -- uv run --directory ${shellQuote(folder)} rxassist-mcp`;
}

/** The entry for Claude Desktop's configuration file. */
export function claudeDesktopConfig(folder: string) {
  const rxassist = {
    command: "uv",
    args: ["run", "--directory", folder, "rxassist-mcp"],
  };
  return JSON.stringify({ mcpServers: { rxassist } }, null, 2);
}
