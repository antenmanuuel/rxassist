import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";

import type { LabelDetail, Section } from "@/lib/labels";

import {
  chooseTopic,
  type Compared,
  coverage,
  LabelComparison,
} from "./label-comparison";

const label = (title: string, category: "otc" | "prescription") =>
  ({
    set_id: `${title}-id`,
    version: 3,
    category,
    title,
    manufacturer: "Example Labs",
    effective_date: "2026-01-02",
    retrieved_at: "2026-01-03T00:00:00Z",
    source_url: "https://example.test",
    products: [],
  }) as LabelDetail;

const section = (
  position: number,
  loinc_code: string,
  text: string,
  depth = 0,
): Section => ({
  position,
  parent_position: null,
  depth,
  loinc_code,
  number: null,
  title: `Title ${position}`,
  text,
});

const alpha: Compared = {
  label: label("Alpha", "prescription"),
  sections: [
    section(1, "34067-9", "Alpha treats pain."),
    section(2, "34084-4", "Alpha may cause a rash."),
  ],
};
const beta: Compared = {
  label: label("Beta", "otc"),
  sections: [section(1, "34067-9", "Beta relieves headache.")],
};

test("topics show which labels cover them", () => {
  expect(
    coverage([alpha, beta]).map((topic) => [
      topic.id,
      topic.in.map(({ label }) => label.title),
    ]),
  ).toEqual([
    ["uses", ["Alpha", "Beta"]],
    ["effects", ["Alpha"]],
  ]);
  // The first topic in both, unless another one was asked for.
  expect(chooseTopic([alpha, beta])).toBe("uses");
  expect(chooseTopic([alpha, beta], "effects")).toBe("effects");
  expect(chooseTopic([alpha, beta], "storage")).toBe("uses");
});

test("the same topic side by side, with each label's text and source", () => {
  render(
    <LabelComparison
      compared={[alpha, beta]}
      topic="uses"
      topicHref="/compare?a=x&b=y&topic="
    />,
  );

  const [first, second] = screen.getAllByRole("region");
  expect(within(first).getByText("Alpha treats pain.")).toBeVisible();
  expect(within(second).getByText("Beta relieves headache.")).toBeVisible();
  expect(
    within(first).getByRole("link", { name: "See it in the full label" }),
  ).toHaveAttribute("href", "/labels/Alpha-id?version=3#section-1");
  expect(
    screen.getByRole("link", { name: /What is it used for/ }),
  ).toHaveAttribute("aria-current", "true");
  expect(
    screen.getByRole("link", { name: /side effects.*Only in Alpha/ }),
  ).toHaveAttribute("href", "/compare?a=x&b=y&topic=effects");
});

test("a label without the topic says so", () => {
  render(
    <LabelComparison
      compared={[alpha, beta]}
      topic="effects"
      topicHref="/compare?topic="
    />,
  );
  expect(screen.getByText(/This label has no section on/)).toHaveTextContent(
    "Drug Facts on products sold without a prescription are shorter",
  );
});
