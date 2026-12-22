import type { Category } from "@/lib/labels";

export const categoryName: Record<Category, string> = {
  otc: "Over the counter",
  prescription: "Prescription",
};

/** Says whether a product is sold without a prescription. */
export function CategoryBadge({ category }: { category: Category }) {
  return (
    <span
      className={`inline-block rounded-full px-3 py-1 text-[0.9375rem] font-semibold whitespace-nowrap text-topic-ink ${
        category === "otc" ? "bg-topic-dosing" : "bg-topic-uses"
      }`}
    >
      {categoryName[category]}
    </span>
  );
}
