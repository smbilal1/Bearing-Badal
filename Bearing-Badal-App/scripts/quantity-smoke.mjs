import { chromium, expect } from "@playwright/test";
import { existsSync, mkdirSync } from "node:fs";

const executablePath = process.env.PREVIEW_BROWSER_PATH ?? [
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
].find(existsSync);
const browser = await chromium.launch({ executablePath });
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
const errors = [];
page.on("pageerror", (error) => errors.push(error.message));
mkdirSync(".preview", { recursive: true });

try {
  await page.goto(process.env.PREVIEW_URL ?? "http://localhost:8081", { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "Welcome back." })).toBeVisible({ timeout: 60000 });
  await page.getByLabel("Email", { exact: true }).fill("demo@bearingbadal.com");
  await page.getByLabel("Password", { exact: true }).fill("demo-password");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByLabel("Search bearings", { exact: true }).fill("6205");
  await page.getByRole("button", { name: "View bearing 6205, SKF", exact: true }).click();

  const input = page.getByLabel("Required quantity", { exact: true });
  const rail = page.getByTestId("quantity-scroll");
  await expect(input).toHaveValue("1");
  await expect.poll(() => rail.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);
  const centeredOffset = await rail.evaluate((element) => element.scrollLeft);
  const bearingNumber = page.getByTestId("bearing-number");
  expect(await bearingNumber.evaluate((element) => parseFloat(getComputedStyle(element).lineHeight) >= parseFloat(getComputedStyle(element).fontSize))).toBe(true);

  // Type across both the debounce timer and the availability-result render.
  const originalInput = await input.elementHandle();
  await input.fill("12");
  await expect(page.getByText("Available", { exact: true })).toBeVisible();
  await expect(input).toBeFocused();
  expect(await input.evaluate((element, original) => element === original, originalInput)).toBe(true);
  await input.press("End");
  await input.press("3");
  await expect(input).toHaveValue("123");
  await expect(page.getByText("Available", { exact: true })).toBeVisible();
  await expect(input).toBeFocused();

  async function scrollBy(amount, expected) {
    await rail.evaluate((element, delta) => { element.scrollLeft += delta; }, amount);
    await expect(input).toHaveValue(String(expected));
    await expect.poll(() => rail.evaluate((element) => element.scrollLeft)).toBe(centeredOffset);
    // A programmatic recenter must not commit a second quantity change.
    await expect(page.getByText("Available", { exact: true })).toBeVisible();
    await expect(input).toHaveValue(String(expected));
  }

  await scrollBy(128, 125);
  await scrollBy(-192, 122);
  await scrollBy(64, 123);
  await scrollBy(-64, 122);

  // Highlight the next number continuously before the gesture has settled.
  await input.fill("24");
  const nextLabel = page.getByTestId("quantity-label-25");
  const opacityBefore = await nextLabel.evaluate((element) => Number(getComputedStyle(element).opacity));
  await rail.evaluate((element) => { element.scrollLeft += 32; });
  await expect.poll(() => nextLabel.evaluate((element) => Number(getComputedStyle(element).opacity)), { timeout: 150 }).toBeGreaterThan(opacityBefore);
  await page.screenshot({ path: ".preview/quantity-mid-scroll.png", fullPage: true });
  await expect.poll(() => rail.evaluate((element) => element.scrollLeft)).toBe(centeredOffset);

  await input.fill("1");
  await scrollBy(-128, 1);
  await expect(page.getByRole("button", { name: "Decrease quantity", exact: true })).toBeDisabled();
  await input.fill("100000");
  await scrollBy(128, 100000);
  await expect(page.getByRole("button", { name: "Increase quantity", exact: true })).toBeDisabled();
  await scrollBy(-64, 99999);

  await input.fill("24");
  await expect(input).toBeFocused();
  await expect(page.getByText("Available", { exact: true })).toBeVisible();
  await expect(input).toBeFocused();
  await page.screenshot({ path: ".preview/quantity-fixed.png", fullPage: true });
  expect(errors).toEqual([]);
  console.log("Quantity regression passed: focus through typing and availability updates, both scroll directions, recentering, and quantity limits.");
} catch (error) {
  await page.screenshot({ path: ".preview/quantity-failure.png", fullPage: true });
  throw error;
} finally {
  await browser.close();
}
