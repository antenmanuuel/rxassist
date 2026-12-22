import type { MedicationFilters } from "./labels";

type Kind = NonNullable<MedicationFilters["kind"]>;
type FormGroup = NonNullable<MedicationFilters["form"]>;

export const kindName: Record<Kind, string> = {
  brand: "Brand name",
  generic: "Generic",
  store: "Store brand",
};

export const formName: Record<FormGroup, string> = {
  tablet: "Tablet",
  capsule: "Capsule",
  liquid: "Liquid or powder to dissolve",
  skin: "Cream, gel or ointment",
  patch: "Patch",
  spray: "Spray",
  lozenge: "Lozenge or gum",
  suppository: "Suppository",
  other: "Other",
};

type Params = Record<string, string | string[] | undefined>;

/** Reads the filters from the address, leaving out anything that is not a known choice. */
export function readFilters(params: Params): MedicationFilters {
  const { type, kind, form, manufacturer } = params;
  const filters: MedicationFilters = {};
  if (type === "otc" || type === "prescription") filters.category = type;
  if (typeof kind === "string" && Object.hasOwn(kindName, kind)) {
    filters.kind = kind as Kind;
  }
  if (typeof form === "string" && Object.hasOwn(formName, form)) {
    filters.form = form as FormGroup;
  }
  if (typeof manufacturer === "string" && manufacturer.trim()) {
    filters.manufacturer = manufacturer.trim().slice(0, 200);
  }
  return filters;
}

/** The address parameters for a search and its filters, without the empty ones. */
export function toQuery(
  search: string,
  { category, kind, form, manufacturer }: MedicationFilters,
): Record<string, string> {
  const query = { search, type: category, kind, form, manufacturer };
  return Object.fromEntries(
    Object.entries(query).filter((entry): entry is [string, string] =>
      Boolean(entry[1]),
    ),
  );
}
