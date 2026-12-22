import reference from "./mcp-reference.json";

export type Reference = typeof reference;
export type Tool = Reference["tools"][number];
/** One input of a tool, recorded from the schema that the server gives to assistants. */
export type Input = {
  name: string;
  about: string;
  required: boolean;
  type: string;
  choices?: string[];
  minimum?: number;
  maximum?: number;
  longest?: number;
  pattern?: string;
};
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

/** What a form field holds before it becomes an argument. */
export type Values = Record<string, string | boolean>;

/** The recorded example as form values. */
export function toValues(inputs: Input[], args: object): Values {
  const example = args as Record<string, unknown>;
  return Object.fromEntries(
    inputs.map(({ name, type }) => {
      const value = example[name];
      if (type === "boolean") return [name, value === true];
      if (Array.isArray(value)) return [name, value.join("\n")];
      return [name, value === undefined ? "" : String(value)];
    }),
  );
}

/** Form values as the arguments that an assistant would send. Leaves out what is empty. */
export function toArguments(inputs: Input[], values: Values) {
  const args: Record<string, unknown> = {};
  for (const { name, type } of inputs) {
    const value = values[name];
    if (value === true) args[name] = true;
    if (typeof value !== "string" || !value.trim()) continue;
    if (type === "integer") args[name] = Number(value);
    else if (type === "array") args[name] = value.trim().split(/[\s,]+/);
    else args[name] = value.trim();
  }
  return args;
}

/** Leaves out the parts of a refusal that only help a programmer. */
export const readableProblem = (text: string) =>
  text
    .split("\n")
    .filter((line) => !line.includes("errors.pydantic.dev"))
    .map((line) => line.replace(/ \[type=\w+\]$/, ""))
    .join("\n")
    .replace(/^Error executing tool \w+: /, "")
    .replace(/^\d+ validation errors? for \w+\n/, "Check these inputs:\n");
