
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

  test("saves job details successfully", async ({ page }) => {
    await page.getByLabel(/Job Title/).fill("Software Developer");

    await page
      .getByLabel("Job Description")
      .fill("Build and maintain software applications.");

    await page.getByLabel("Your Skills").fill("Java");
    await page.getByRole("button", { name: "Add", exact: true }).click();

    await page.getByRole("button", { name: "Analyze My Job" }).click();

    await expect(
      page.getByText("Your job details have been saved successfully!")
    ).toBeVisible();

    await expect(
      page.getByText(/Job Title: Software Developer/)
    ).toBeVisible();

    await expect(
      page.getByText(/Skills: Java/)
    ).toBeVisible();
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
