import type { Product } from "./labels";

/** Turns "2026-12-10" into "December 10, 2026" without shifting the day. */
export function formatDate(isoDate: string): string {
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "long",
    timeZone: "UTC",
  }).format(new Date(`${isoDate}T00:00:00Z`));
}

/** Lists strengths by form, such as "Tablet, film coated: 25 mg, 50 mg". */
export function describeProducts(products: Product[]): string[] {
  const strengthsByForm = new Map<string, Set<string>>();
  for (const { dosage_form, strength } of products) {
    const form = sentenceCase(dosage_form ?? "Form not stated");
    const strengths = strengthsByForm.get(form) ?? new Set();
    // "ug" is easily misread as "mg", so US safety guidance prefers "mcg".
    if (strength) strengths.add(strength.replace(/\bug\b/g, "mcg"));
    strengthsByForm.set(form, strengths);
  }
  return [...strengthsByForm].map(([form, strengths]) =>
    strengths.size ? `${form}: ${listStrengths(strengths)}` : form,
  );
}

function listStrengths(strengths: Set<string>): string {
  return (
    [...strengths]
      .sort((a, b) => a.localeCompare(b, "en", { numeric: true }))
      // Non-breaking spaces keep a number and its unit on the same line.
      .map((strength) => strength.replaceAll(" ", "\u00a0"))
      .join(", ")
  );
}

function sentenceCase(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1).toLowerCase();
}

/** "Acetaminophen, aspirin, and caffeine" */
export function nameIngredients(ingredients: string[]): string {
  const text = new Intl.ListFormat("en").format(ingredients);
  return text.charAt(0).toUpperCase() + text.slice(1);
}
