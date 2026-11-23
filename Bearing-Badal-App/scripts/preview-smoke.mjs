import { chromium, expect } from "@playwright/test";
import { existsSync, mkdirSync } from "node:fs";

const executablePath = process.env.PREVIEW_BROWSER_PATH ?? [
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
].find(existsSync);
const browser = await chromium.launch({ executablePath });
const context = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
const page = await context.newPage();
const errors = [];
const backendRequests = [];
page.on("pageerror", (error) => errors.push(error.message));
page.on("console", (message) => { if (message.type() === "error") errors.push(message.text()); });
page.on("request", (request) => { if (request.url().includes("/api/v1/")) backendRequests.push(request.url()); });
mkdirSync(".preview", { recursive: true });

try {
  const previewUrl = process.env.PREVIEW_URL ?? "http://localhost:8081";
  await page.goto(previewUrl, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "Welcome back." })).toBeVisible({ timeout: 60000 });
  await page.screenshot({ path: ".preview/login.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 763 });
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeInViewport();
  await page.setViewportSize({ width: 390, height: 844 });

  await page.getByRole("button", { name: "Create an account", exact: true }).click();
  await page.getByLabel("Email", { exact: true }).fill("preview@bearingbadal.test");
  await page.getByLabel("Mobile number", { exact: true }).fill("+923001234567");
  await page.getByLabel("Password", { exact: true }).fill("preview-password");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await page.getByLabel("Verification code", { exact: true }).fill("482913");
  await page.getByRole("button", { name: "Verify email and continue", exact: true }).click();
  await expect(page.getByText("Enter a bearing number to search.")).toBeVisible();
  await expect(page.getByRole("button", { name: /View bearing/ })).toHaveCount(0);
  await page.screenshot({ path: ".preview/search-home.png", fullPage: true });

  await page.getByLabel("Search bearings", { exact: true }).fill("6205");
  await expect(page.getByRole("button", { name: /^View bearing 6205,/ })).toHaveCount(3);
  await page.getByRole("button", { name: "Open filters", exact: true }).click();
  await page.getByRole("radio", { name: "NSK", exact: true }).click();
  await page.getByRole("radio", { name: "Lahore", exact: true }).click();
  await page.screenshot({ path: ".preview/search-filters.png", fullPage: true });
  await page.getByRole("button", { name: "Apply filters", exact: true }).click();
  await expect(page.getByRole("button", { name: /^View bearing 6205,/ })).toHaveCount(1);
  await page.getByRole("button", { name: "View bearing 6205, NSK", exact: true }).click();
  await expect(page.getByText("Not available in this quantity", { exact: true })).toBeVisible({ timeout: 10000 });
  await page.screenshot({ path: ".preview/quantity.png", fullPage: true });
  await page.getByRole("button", { name: "Request a quote", exact: true }).click();
  await page.getByRole("radio", { name: "WhatsApp", exact: true }).click();
  await page.getByRole("checkbox").click();
  await page.getByRole("button", { name: "Send quote request", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Your request is ready." })).toBeVisible();
  await expect(page.getByText("Reply via: WhatsApp")).toBeVisible();
  await expect(page.getByText("Ordered on request", { exact: true })).toBeVisible();
  await page.screenshot({ path: ".preview/confirmation.png", fullPage: true });
  await page.getByRole("button", { name: "View My Requests", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Open request DEMO-/ })).toHaveCount(4);
  await page.getByRole("button", { name: "Filter requests", exact: true }).click();
  await page.getByRole("radio", { name: "NSK", exact: true }).click();
  await page.getByRole("button", { name: "Apply filters", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Open request / })).toHaveCount(1);
  await page.getByRole("tab", { name: "Account", exact: true }).click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Welcome back." })).toBeVisible();

  await page.getByLabel("Email", { exact: true }).fill("demo@bearingbadal.com");
  await page.getByLabel("Password", { exact: true }).fill("demo-password");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByLabel("Search bearings", { exact: true }).fill("6205");
  await page.getByRole("button", { name: "Open filters", exact: true }).click();
  await page.getByRole("button", { name: "Reset filters", exact: true }).click();
  await page.getByRole("button", { name: "Apply filters", exact: true }).click();
  await page.getByRole("button", { name: "View bearing 6205, SKF", exact: true }).click();
  await expect(page.getByText("Available", { exact: true })).toBeVisible({ timeout: 10000 });
  await page.getByRole("button", { name: "Request a quote", exact: true }).click();
  await page.getByRole("button", { name: "Send quote request", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Your request is ready." })).toBeVisible();
  await expect(page.getByText(/demo preview|sample account only/i)).toHaveCount(0);
  expect(errors).toEqual([]);
  expect(backendRequests).toEqual([]);

  for (const viewport of [{ width: 320, height: 568 }, { width: 768, height: 1024 }, { width: 1440, height: 900 }]) {
    await page.setViewportSize(viewport);
    await page.getByRole("button", { name: "Sign in", exact: true }).scrollIntoViewIfNeeded();
    await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  }
  console.log("Preview smoke passed: signup/verification, instructional home, single-brand search, dependent filters, settled availability, unavailable-order consent, reply channel, history, logout and responsive login.");
} catch (error) {
  await page.screenshot({ path: ".preview/failure.png", fullPage: true });
  console.error(errors);
  throw error;
} finally { await browser.close(); }
