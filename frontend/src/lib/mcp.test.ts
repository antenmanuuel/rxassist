import { expect, test } from "vitest";

import { readableProblem, reference, toArguments, toValues } from "./mcp";

test("every recorded example survives the form unchanged", () => {
  for (const { inputs, example } of reference.tools) {
    const values = toValues(inputs, example.arguments);
    expect(toArguments(inputs, values)).toEqual(example.arguments);
  }
});

test("leaves out empty inputs and splits lists", () => {
  const input = { about: "", required: false };
  const inputs = [
    { ...input, name: "ids", type: "array" },
    { ...input, name: "limit", type: "integer" },
    { ...input, name: "note", type: "string" },
  ];
  const values = { ids: " a, b\nc ", limit: "0", note: "  " };
  expect(toArguments(inputs, values)).toEqual({
    ids: ["a", "b", "c"],
    limit: 0,
  });
});

test("shows a refusal without the programmer's details", () => {
  const text =
    "Error executing tool get_drug_label: 1 validation error for get_drug_labelArguments\nset_id\n  Input should be a valid UUID [type=uuid_parsing]\n    For further information visit https://errors.pydantic.dev/2.14/v/uuid_parsing";
  expect(readableProblem(text)).toBe(
    "Check these inputs:\nset_id\n  Input should be a valid UUID",
  );
  expect(
    readableProblem("Error executing tool x: Too many calls. Wait a minute."),
  ).toBe("Too many calls. Wait a minute.");
});
