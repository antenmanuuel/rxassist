import { expect, test } from "@playwright/test";

// The two labels in scripts/serve_browser_tests.py.
const ALPHA = "00000000-0000-0000-0000-000000000001";
const UNKNOWN = "00000000-0000-0000-0000-000000000009";

const pages = [
  ["/", "Know your medicine before you take it"],
  ["/search", "Search the labels"],
  ["/assistant", "Give it more than one thing to do"],
  ["/medications", "Medications"],
  [`/labels/${ALPHA}`, "Alpha"],
  [`/labels/${ALPHA}/changes`, "What changed in Alpha"],
  ["/compare", "Compare two labels"],
  ["/connect", "Let your assistant read the label"],
  ["/evaluation", "How well it works"],
  ["/status", "System status"],
] as const;

for (const [path, heading] of pages) {
  test(`${path} opens without errors and fits the screen`, async ({ page }) => {
    const problems: string[] = [];
    page.on("console", (message) => {
      if (message.type() === "error") problems.push(message.text());
    });
    page.on("pageerror", (error) => problems.push(error.message));

    const response = await page.goto(path);

    expect(response?.status()).toBe(200);
    await expect(
      page.getByRole("heading", { level: 1, name: heading, exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Loading…")).toHaveCount(0);
    const { width, screen } = await page.evaluate(() => ({
      width: document.documentElement.scrollWidth,
      screen: document.documentElement.clientWidth,
    }));
    expect(width).toBeLessThanOrEqual(screen);
    expect(problems).toEqual([]);
  });
}

for (const path of [`/labels/${UNKNOWN}`, "/medications/999", "/nothing"]) {
  test(`${path} is a real 404`, async ({ page }) => {
    const response = await page.goto(path);

    expect(response?.status()).toBe(404);
    await expect(
      page.getByRole("heading", { name: "Page not found" }),
    ).toBeVisible();
  });
}
