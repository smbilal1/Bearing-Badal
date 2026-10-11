import { chromium, expect } from "@playwright/test";
import { existsSync, mkdirSync } from "node:fs";

const executablePath =
  process.env.PREVIEW_BROWSER_PATH ??
  [
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  ].find(existsSync);
const browser = await chromium.launch({ executablePath });
const context = await browser.newContext({
  viewport: { width: 390, height: 844 },
  isMobile: true,
  hasTouch: true,
});
const page = await context.newPage();
const errors = [];
const backendRequests = [];
page.on("pageerror", (error) => errors.push(error.message));
page.on("console", (message) => {
  if (message.type() === "error") errors.push(message.text());
});
page.on("request", (request) => {
  if (request.url().includes("/api/v1/")) backendRequests.push(request.url());
});
mkdirSync(".preview", { recursive: true });
try {
  await page.goto(process.env.PREVIEW_URL ?? "http://localhost:8081", {
    waitUntil: "domcontentloaded",
  });
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible({ timeout: 60000 });
  await page.screenshot({ path: ".preview/login.png", fullPage: true });
  await page.getByRole("textbox", { name: "Username", exact: true }).fill("wrong");
  await page.getByLabel("Password", { exact: true }).fill("wrong");
  await page
    .getByRole("button", { name: "Sign in to demo", exact: true })
    .click();
  await expect(
    page.getByText("Use the demo username and password shown below."),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "First time? Set your password", exact: true })
    .click();
  await page.getByRole("textbox", { name: "Username", exact: true }).fill("demo.customer");
  await page.getByLabel("Setup code", { exact: true }).fill("DEMO-SETUP");
  await page.getByLabel("New password", { exact: true }).fill("demo-password");
  await page.getByLabel("Confirm password", { exact: true }).fill("mismatch");
  await page
    .getByRole("button", { name: "Set password and enter demo", exact: true })
    .click();
  await expect(page.getByText("Your passwords do not match.")).toBeVisible();
  await page
    .getByLabel("Confirm password", { exact: true })
    .fill("demo-password");
  await page
    .getByRole("button", { name: "Set password and enter demo", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Find your bearing." }),
  ).toBeVisible();
  await page.screenshot({ path: ".preview/search.png", fullPage: true });
  await page
    .getByLabel("Search bearings", { exact: true })
    .fill("not-a-bearing");
  await expect(
    page.getByRole("heading", { name: "No matching bearings" }),
  ).toBeVisible();
  await page.getByLabel("Search bearings", { exact: true }).fill("6205");
  await page
    .getByRole("button", { name: "View bearing 6205", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Check availability", exact: true }),
  ).toBeDisabled();
  await page
    .getByRole("radio", {
      name: "SKF, 2RS · Rubber seals, Demo Industrial Supply",
      exact: true,
    })
    .click();
  await page.getByLabel("Required quantity", { exact: true }).fill("1.5");
  await page
    .getByRole("button", { name: "Check availability", exact: true })
    .click();
  await expect(
    page.getByText("Enter a whole number between 1 and 100,000 for this demo."),
  ).toBeVisible();
  await page.getByLabel("Required quantity", { exact: true }).fill("24");
  await page
    .getByRole("button", { name: "Check availability", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Available", exact: true }),
  ).toBeVisible();
  await page.getByLabel("Required quantity", { exact: true }).fill("25");
  await expect(
    page.getByRole("button", { name: "Request a demo quote", exact: true }),
  ).toHaveCount(0);
  await page
    .getByRole("radio", {
      name: "NSK, ZZ · Metal shields, Demo Bearing Traders",
      exact: true,
    })
    .click();
  await page
    .getByRole("button", { name: "Check availability", exact: true })
    .click();
  await expect(
    page.getByRole("heading", {
      name: "Not available in that quantity",
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Request a demo quote", exact: true }),
  ).toHaveCount(0);
  await page
    .getByRole("radio", {
      name: "SKF, 2RS · Rubber seals, Demo Industrial Supply",
      exact: true,
    })
    .click();
  await page
    .getByRole("button", { name: "Check availability", exact: true })
    .click();
  await page.screenshot({ path: ".preview/availability.png", fullPage: true });
  await page
    .getByRole("button", { name: "Request a demo quote", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Your request is ready." }),
  ).toBeVisible();
  await expect(page.getByText("DEMO-000104", { exact: true })).toBeVisible();
  await page.screenshot({ path: ".preview/confirmation.png", fullPage: true });
  await page
    .getByRole("button", { name: "View My Requests", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Open request DEMO-000104", exact: true }),
  ).toHaveCount(1);
  await page.screenshot({ path: ".preview/history.png", fullPage: true });
  await page.getByRole("button", { name: "Quoted", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Open request DEMO-000102", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Open request DEMO-000104", exact: true }),
  ).toHaveCount(0);
  await page.getByRole("tab", { name: "Account", exact: true }).click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible();
  await page.goto("http://localhost:8081/bearing/6205");
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible();
  expect(errors).toEqual([]);
  expect(backendRequests).toEqual([]);
  console.log(
    "Preview smoke passed: activation, search, quantity validation/reset, both availability results, quote/history, logout guards, no backend requests.",
  );
} catch (error) {
  await page.screenshot({ path: ".preview/failure.png", fullPage: true });
  console.error(errors);
  throw error;
} finally {
  await browser.close();
}
