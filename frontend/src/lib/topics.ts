import type { Section } from "./labels";

export type TopicId =
  | "uses"
  | "avoid"
  | "warnings"
  | "effects"
  | "interactions"
  | "dosing"
  | "overdose"
  | "storage"
  | "stop";

export type Topic = { id: TopicId; question: string; codes: string[] };

// LOINC codes are the same on every label, unlike titles and numbers. The first code
// that a label has wins. The last ones are from the Drug Facts on products sold without
// a prescription.
export const topics: Topic[] = [
  { id: "uses", question: "What is it used for?", codes: ["34067-9"] },
  {
    id: "avoid",
    question: "Who should not take it?",
    codes: ["34070-3", "50570-1"],
  },
  {
    id: "warnings",
    question: "What are the warnings?",
    codes: ["43685-7", "34071-1"],
  },
  { id: "effects", question: "What are the side effects?", codes: ["34084-4"] },
  {
    id: "interactions",
    question: "What does it interact with?",
    codes: ["34073-7", "50568-5"],
  },
  { id: "dosing", question: "How is it dosed?", codes: ["34068-7"] },
  {
    id: "overdose",
    question: "What if someone takes too much?",
    codes: ["34088-5", "50565-1"],
  },
  {
    id: "storage",
    question: "How should it be stored?",
    codes: ["44425-7", "34069-5"],
  },
  {
    id: "stop",
    question: "When should someone stop and ask a doctor?",
    codes: ["50566-9"],
  },
];

/** Tile and marker color of each topic, the same everywhere in the app. */
export const topicColor: Record<TopicId, string> = {
  uses: "bg-topic-uses",
  avoid: "bg-topic-avoid",
  warnings: "bg-topic-warnings",
  effects: "bg-topic-effects",
  interactions: "bg-topic-interactions",
  dosing: "bg-topic-dosing",
  overdose: "bg-topic-overdose",
  storage: "bg-topic-storage",
  // Drug Facts have no list of side effects, so the two never appear together.
  stop: "bg-topic-effects",
};

/** Finds the section for each question. Questions a label does not cover are left out. */
export function findTopics(sections: Section[]) {
  return topics.flatMap((topic) => {
    for (const code of topic.codes) {
      const section = sections.find((item) => item.loinc_code === code);
      if (section) return [{ ...topic, position: section.position }];
    }
    return [];
  });
}

/** The section on a topic and the subsections under it, or none if the label has none. */
export function topicSections(sections: Section[], id: TopicId): Section[] {
  const topic = topics.find((item) => item.id === id);
  if (!topic) return [];
  for (const code of topic.codes) {
    const start = sections.findIndex((item) => item.loinc_code === code);
    if (start === -1) continue;
    const depth = sections[start].depth;
    const end = sections.findIndex(
      (item, index) => index > start && item.depth <= depth,
    );
    return sections.slice(start, end === -1 ? undefined : end);
  }
  return [];
}
