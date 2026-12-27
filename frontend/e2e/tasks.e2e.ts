import { expect, test, type Page } from "@playwright/test";

const ALPHA = "00000000-0000-0000-0000-000000000001";
const BETA = "00000000-0000-0000-0000-000000000002";

async function ask(page: Page, question: string) {
  await page.goto("/search");
  const box = page.getByRole("combobox").first();
  await box.fill(question);
  await box.press("Enter");
}

test("finds a medication while typing and opens its label", async ({
  page,
}) => {
  await page.goto("/medications");
  await expect(page.getByRole("link", { name: /Alphaine/ })).toBeVisible();
  await page.getByRole("combobox").first().pressSequentially("alp");
  await page.getByRole("option", { name: "Alphaine" }).click();
  await expect(page).toHaveURL(/\/medications\/\d+$/);

  await page.getByRole("link", { name: /Example Labs/ }).click();

  await expect(page).toHaveURL(`/labels/${ALPHA}`);
  await expect(page.getByText("A rash is common.")).toBeVisible();
});

test("the list does not replace a search box that someone may be typing in", async ({
  request,
}) => {
  // The page arrives in two parts. A box in the first part, sent again with the second,
  // would lose the text typed in between.
  const html = await (await request.get("/medications")).text();

  expect(html).toContain("Alphaine");
  expect(html.match(/<input[^>]*type="search"/g)).toHaveLength(1);
});

test("a search result opens the label at its section", async ({ page }) => {
  await ask(page, "Is a rash common with Alpha?");
  const result = page.getByRole("article").first();
  await expect(result.getByRole("blockquote")).toHaveText("A rash is common.");

  await result.getByRole("link", { name: "Read this section" }).click();

  await expect(page).toHaveURL(`/labels/${ALPHA}?version=2#section-2`);
  await expect(page.locator("#section-2")).toBeInViewport();
});

test("a question never becomes part of an address that a server sees", async ({
  page,
}) => {
  const addresses: string[] = [];
  page.on("request", (request) => addresses.push(request.url()));

  await ask(page, "zebrafish rash");

  await expect(page.getByRole("article").first()).toBeVisible();
  // The browser keeps the part after "#" to itself.
  const sent = addresses.map((address) => address.split("#")[0]);
  expect(sent.length).toBeGreaterThan(0);
  expect(sent.filter((address) => address.includes("zebrafish"))).toEqual([]);
});

test("a misspelled name limits the search, says so and can be undone", async ({
  page,
}) => {
  await ask(page, "Is a rash common with betiane?");
  await expect(
    page.getByText("Showing only labels for Betaine."),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Alpha" })).toHaveCount(0);

  await page.getByRole("button", { name: "Search all labels" }).click();

  await expect(
    page.getByRole("heading", { name: "Alpha" }).first(),
  ).toBeVisible();
});

test("an emergency gets a number to call and no passages", async ({ page }) => {
  await ask(page, "I have chest pain and can't breathe");

  await expect(
    page.getByRole("heading", { name: "This may need help right now" }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: "911" })).toHaveAttribute(
    "href",
    "tel:911",
  );
  await expect(page.getByRole("article")).toHaveCount(0);
});

test("compares the same part of two chosen labels", async ({ page }) => {
  await page.goto(`/compare?a=${ALPHA}`);
  const second = page.getByRole("main").getByRole("combobox");
  await second.pressSequentially("bet");
  await page.getByRole("option", { name: "Betaine" }).click();
  await page.getByRole("link", { name: /Beta Example Labs/ }).click();
  await expect(page).toHaveURL(new RegExp(`b=${BETA}`));

  await page.getByRole("link", { name: "What are the warnings?" }).click();

  await expect(page.getByText("A rash is common.")).toBeVisible();
  await expect(page.getByText("May cause sleepiness.")).toBeVisible();
});

test("marks the words that changed between two versions", async ({ page }) => {
  await page.goto(`/labels/${ALPHA}`);
  await page.getByRole("link", { name: "See what changed" }).click();

  const changes = page.getByRole("region", { name: /Changed sections/ });
  await expect(changes.getByRole("deletion")).toHaveText("rare.");
  await expect(changes.getByRole("insertion")).toHaveText("common.");
});

test("every main page can be reached from the top bar", async ({
  page,
  isMobile,
}) => {
  await page.goto("/");
  for (const name of ["Search", "Medications", "Compare", "Connect"]) {
    if (isMobile) await page.getByRole("button", { name: "Menu" }).click();
    const link = page
      .getByRole("navigation", { name: "Main" })
      .getByRole("link", { name });
    await link.click();
    await expect(page).toHaveURL(`/${name.toLowerCase()}`);
  }
});
