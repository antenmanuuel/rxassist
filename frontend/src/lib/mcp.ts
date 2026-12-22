import reference from "./mcp-reference.json";

export type Reference = typeof reference;
export type Tool = Reference["tools"][number];
export type Scenario = Reference["scenarios"][number];

export const groups = [
  {
    id: "symptoms",
    name: "Symptoms and stores",
    about: "What to buy without a prescription, and where.",
    color: "bg-topic-avoid",
  },
  {
    id: "find",
    name: "Find",
    about: "Get from a name or a question to the right label.",
    color: "bg-topic-uses",
  },
  {
    id: "read",
    name: "Read",
    about: "Read the exact words, or the same part of several labels.",
    color: "bg-topic-storage",
  },
  {
    id: "check",
    name: "Check",
    about: "Make sure a quote is real and see where it came from.",
    color: "bg-topic-dosing",
  },
] as const;

export { reference };

/** What an assistant sends, in the form of the protocol. */
export const callText = (tool: string, args: object) =>
  JSON.stringify({ name: tool, arguments: args }, null, 2);

export const resultText = (result: unknown) => JSON.stringify(result, null, 2);
