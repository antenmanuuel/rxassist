import type { components } from "./api/schema";

export type AssistantAnswer = components["schemas"]["AssistantAnswerEvent"];
export type ToolStarted = components["schemas"]["ToolStartedEvent"];
export type AssistantStreamEvent =
  | ToolStarted
  | components["schemas"]["ToolFinishedEvent"]
  | AssistantAnswer
  | components["schemas"]["FailedEvent"];

export type Step = ToolStarted & { ok?: boolean };

/** What a tool call does, in words a reader knows. */
export function describeStep({ name, arguments: given }: ToolStarted): string {
  const text = (key: string) => String(given[key] ?? "");
  switch (name) {
    case "search_medications":
      return `Look up ${text("name")}`;
    case "search_drug_documentation":
      return `Search the labels for “${text("question")}”`;
    case "get_drug_label":
      return "Open a label’s table of contents";
    case "get_label_section":
      return "Read a section of a label";
    case "compare_drug_labels": {
      const labels = Array.isArray(given.set_ids) ? given.set_ids.length : 2;
      return `Compare ${text("topic").replaceAll("_", " ")} in ${labels} labels`;
    }
    case "get_label_history":
      return "Check when a label changed";
    case "find_otc_options":
      return "Find products sold without a prescription";
    case "find_nearby_stores":
      return `Find stores near ${text("postal_code")}`;
    default:
      return name;
  }
}
