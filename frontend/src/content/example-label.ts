// Text copied from one published label so the landing page can show a real passage
// before search exists. Do not edit the wording; it is presented as a quotation.

import type { TopicId } from "@/lib/topics";

export type Example = {
  id: string;
  topic: TopicId;
  question: string;
  section: number;
  heading: string;
  lead?: string;
  highlight: string[];
  rest?: string;
};

export const exampleLabel = {
  product: "Metformin hydrochloride extended-release tablets",
  manufacturer: "Granules Pharmaceuticals Inc.",
  version: 21,
  effectiveDate: "December 10, 2026",
  url: "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=6d6ee6f8-9650-ff4f-e053-2991aa0acf19",
  // This label has no sections 9 or 15.
  sections: [
    [1, "Indications and usage"],
    [2, "Dosage and administration"],
    [3, "Dosage forms and strengths"],
    [4, "Contraindications"],
    [5, "Warnings and precautions"],
    [6, "Adverse reactions"],
    [7, "Drug interactions"],
    [8, "Use in specific populations"],
    [10, "Overdosage"],
    [11, "Description"],
    [12, "Clinical pharmacology"],
    [13, "Nonclinical toxicology"],
    [14, "Clinical studies"],
    [16, "How supplied/storage and handling"],
    [17, "Patient counseling information"],
  ] as const,
} as const;

export const examples: [Example, ...Example[]] = [
  {
    id: "contraindications",
    topic: "avoid",
    question: "Who should not take it?",
    section: 4,
    heading: "4 Contraindications",
    lead: "Metformin hydrochloride extended-release tablets are contraindicated in patients with:",
    highlight: [
      "Severe renal impairment (eGFR below 30 mL/min/1.73 m²) [see Warnings and Precautions (5.1)].",
      "Hypersensitivity to metformin.",
      "Acute or chronic metabolic acidosis, including diabetic ketoacidosis, with or without coma.",
    ],
  },
  {
    id: "alcohol",
    topic: "interactions",
    question: "Does it interact with alcohol?",
    section: 7,
    heading: "7 Drug interactions: Alcohol",
    lead: "Clinical Impact: Alcohol is known to potentiate the effect of metformin on lactate metabolism.",
    highlight: [
      "Intervention: Warn patients against excessive alcohol intake while receiving metformin hydrochloride extended-release tablets.",
    ],
  },
  {
    id: "overdose",
    topic: "overdose",
    question: "What if someone takes too much?",
    section: 10,
    heading: "10 Overdosage",
    highlight: [
      "In the event of an overdose with metformin hydrochloride extended-release tablets, consider contacting the Poison Help line (1-800-222-1222) or a medical toxicologist for additional overdosage management recommendations.",
    ],
    rest: "Overdose of metformin hydrochloride has occurred, including ingestion of amounts greater than 50 grams.",
  },
  {
    id: "storage",
    topic: "storage",
    question: "How should it be stored?",
    section: 16,
    heading: "16.2 Storage",
    highlight: [
      "Store at 20° to 25°C (68° to 77°F); excursions permitted between 15° to 30°C (59° to 86°F) [see USP Controlled Room Temperature].",
    ],
    rest: "Dispense in light-resistant container.",
  },
];
