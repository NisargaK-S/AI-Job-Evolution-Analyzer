
import { test, expect } from "@playwright/test";

test.describe("Job Analysis Flow", () => {
  test.beforeEach(async ({ page }) => {
    page.on("console", (msg) => {
      if (msg.type() === "error") {
        console.log("BROWSER CONSOLE ERROR:", msg.text());
      }
    });

    page.on("pageerror", (error) => {
      console.log("BROWSER PAGE ERROR:", error.message);
    });

    await page.goto("/analyze");
    await page.waitForLoadState("networkidle");

    await expect(
      page.getByRole("button", { name: "Analyze My Job" })
    ).toBeVisible();
  });

  test("shows the job analysis page", async ({ page }) => {
    await expect(
      page.getByRole("heading", { name: "Analyze Your Job's Future" })
    ).toBeVisible();

    await expect(
      page.getByRole("button", { name: "Analyze My Job" })
    ).toBeVisible();
  });

  test("validates an empty job title", async ({ page }) => {
    await page.getByRole("button", { name: "Analyze My Job" }).click();

    await expect(
      page.getByText("Please enter a job title.")
    ).toBeVisible();
  });

  test("submits job details and displays analysis results", async ({ page }) => {
  await page.getByLabel(/Job Title/).fill("Software Developer");

  await page
    .getByLabel("Job Description")
    .fill("Build and maintain software applications.");

  await page.getByLabel("Your Skills").fill("Java");
  await page.getByRole("button", { name: "Add", exact: true }).click();

  await page.getByRole("button", { name: "Analyze My Job" }).click();

  await expect(page).toHaveURL(/\/results/, { timeout: 240000 });

  await expect(
    page.getByRole("heading", { name: "Job Evolution Analysis" })
  ).toBeVisible();
  // Open the first task's details
await page.getByRole("button", { name: "View details" }).first().click();

const drawer = page.getByRole("dialog");

await expect(drawer).toBeVisible();
await expect(drawer.getByText("Why this score?")).toBeVisible();
await expect(drawer.getByText("Category")).toBeVisible();
await expect(drawer.getByText("Source and evidence")).toBeVisible();

// Close the drawer
await drawer.getByRole("button", { name: "Close task details" }).click();

await expect(drawer).not.toBeVisible();
});
  test("shows and selects job title suggestions", async ({ page }) => {
    await page.getByLabel(/Job Title/).fill("Software");

    await expect(
      page.getByRole("option", { name: "Software Developer" })
    ).toBeVisible();

    await page.getByRole("option", { name: "Software Developer" }).click();

    await expect(page.getByLabel(/Job Title/)).toHaveValue(
      "Software Developer"
    );
  });

  test("adds and removes a skill", async ({ page }) => {
    await page.getByLabel("Your Skills").fill("Java");
    await page.getByRole("button", { name: "Add", exact: true }).click();

    await expect(
      page.getByRole("button", { name: "Remove Java" })
    ).toBeVisible();

    await page.getByRole("button", { name: "Remove Java" }).click();

    await expect(
      page.getByRole("button", { name: "Remove Java" })
    ).toHaveCount(0);
  });
});
