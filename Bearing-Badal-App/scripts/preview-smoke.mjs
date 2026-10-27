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
  const previewUrl = process.env.PREVIEW_URL ?? "http://localhost:8081";
  await page.goto(previewUrl, {
    waitUntil: "domcontentloaded",
  });
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible({ timeout: 60000 });
  await page.screenshot({ path: ".preview/login.png", fullPage: true });
  // Usable iPhone portrait height after allowing for top/bottom safe areas.
  await page.setViewportSize({ width: 390, height: 763 });
  await expect.poll(() => page.evaluate(() => [...document.querySelectorAll("div")]
    .filter((element) => ["auto", "scroll"].includes(getComputedStyle(element).overflowY) && element.scrollHeight > element.clientHeight + 2)
    .length)).toBe(0);
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeInViewport();
  await expect(page.getByRole("button", { name: "Set your password", exact: true })).toBeInViewport();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(new URL("/activate", previewUrl).toString());
  await page.getByLabel("Username", { exact: true }).fill("demo.customer");
  await page.getByLabel("Setup code", { exact: true }).fill("DEMO-SETUP");
  await page.getByLabel("New password", { exact: true }).fill("demo-new-pass");
  await page
    .getByLabel("Confirm password", { exact: true })
    .fill("demo-new-pass");
  await page
    .getByRole("button", { name: "Set password and sign in", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Find your bearing." }),
  ).toBeVisible();
  await page.getByRole("tab", { name: "Account", exact: true }).click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible();
  await page.goto(previewUrl);
  await page
    .getByRole("textbox", { name: "Username", exact: true })
    .fill("wrong");
  await page.getByLabel("Password", { exact: true }).fill("wrong");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    page.getByText("Check your username and password, then try again."),
  ).toBeVisible();
  await page
    .getByRole("textbox", { name: "Username", exact: true })
    .fill("demo.customer");
  await page.getByLabel("Password", { exact: true }).fill("demo-password");
  await expect(page.getByLabel("Password", { exact: true })).toHaveAttribute(
    "type",
    "password",
  );
  await page
    .getByRole("button", { name: "Show password", exact: true })
    .click();
  await expect(page.getByLabel("Password", { exact: true })).toHaveJSProperty(
    "type",
    "text",
  );
  await page
    .getByRole("button", { name: "Hide password", exact: true })
    .click();
  await expect(page.getByLabel("Password", { exact: true })).toHaveAttribute(
    "type",
    "password",
  );
  await page.getByLabel("Password", { exact: true }).press("Enter");
  await expect(
    page.getByRole("heading", { name: "Find your bearing." }),
  ).toBeVisible();
  await page.screenshot({ path: ".preview/search.png", fullPage: true });
  await expect(page.getByText(/demo preview|sample account only/i)).toHaveCount(0);
  await page.getByRole("button", { name: "Open filters", exact: true }).click();
  await page.getByRole("radio", { name: "SKF", exact: true }).click();
  await page.getByRole("button", { name: "Close filters", exact: true }).click();
  await expect(page.getByRole("button", { name: /^View bearing / })).toHaveCount(4);
  await page.getByRole("button", { name: "Open filters", exact: true }).click();
  await expect(page.getByRole("radio", { name: "All brands", exact: true })).toBeChecked();
  await page.getByRole("radio", { name: "SKF", exact: true }).click();
  await page.getByRole("button", { name: "Apply filters", exact: true }).click();
  await expect(page.getByRole("button", { name: /^View bearing / })).toHaveCount(3);
  await page.getByLabel("Search bearings", { exact: true }).fill("NSK");
  await expect(page.getByRole("heading", { name: "No matching bearings" })).toBeVisible();
  await page.getByRole("button", { name: "Clear search", exact: true }).click();
  await page.getByRole("button", { name: "Open filters", exact: true }).click();
  await page.getByRole("radio", { name: "Tapered roller bearing", exact: true }).click();
  await page.screenshot({ path: ".preview/filters.png", fullPage: true });
  await page.getByRole("button", { name: "Apply filters", exact: true }).click();
  await expect(page.getByRole("button", { name: /^View bearing / })).toHaveCount(1);
  await expect(page.getByRole("button", { name: "View bearing 30205", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Open filters", exact: true }).click();
  await page.getByRole("button", { name: "Reset filters", exact: true }).click();
  await page.getByRole("button", { name: "Apply filters", exact: true }).click();
  await expect(page.getByRole("button", { name: /^View bearing / })).toHaveCount(4);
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
    page.getByText("Enter a whole number between 1 and 100,000."),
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
    page.getByRole("button", { name: "Request a quote", exact: true }),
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
    page.getByRole("button", { name: "Request a quote", exact: true }),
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
    .getByRole("button", { name: "Request a quote", exact: true })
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
  await expect(page.getByRole("button", { name: "Quoted", exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Filter requests", exact: true }).click();
  await page.getByRole("radio", { name: "NTN", exact: true }).click();
  await page.getByLabel("Minimum quantity", { exact: true }).fill("20");
  await page.getByLabel("Maximum quantity", { exact: true }).fill("10");
  await page.getByRole("button", { name: "Apply filters", exact: true }).click();
  await expect(page.getByText("Minimum quantity cannot exceed maximum quantity.")).toBeVisible();
  await page.getByLabel("Minimum quantity", { exact: true }).fill("10");
  await page.getByLabel("Maximum quantity", { exact: true }).fill("20");
  await page.getByRole("button", { name: "Apply filters", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Open request / })).toHaveCount(1);
  await page.getByRole("button", { name: "Open request DEMO-000102", exact: true }).click();
  await page.getByRole("button", { name: "Back to requests", exact: true }).click();
  await expect(page.getByRole("heading", { name: "My Requests", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Clear request filters", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Open request / })).toHaveCount(4);
  await page.getByRole("button", { name: "Filter requests", exact: true }).click();
  await page.getByRole("radio", { name: "Tapered roller", exact: true }).click();
  await page.getByRole("button", { name: "Apply filters", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Open request / })).toHaveCount(1);
  await expect(page.getByRole("button", { name: "Open request DEMO-000101", exact: true })).toBeVisible();
  await page.getByRole("tab", { name: "Account", exact: true }).click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible();
  await page.goto(new URL("/bearing/6205", previewUrl).toString());
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible();
  expect(errors).toEqual([]);
  expect(backendRequests).toEqual([]);
  for (const viewport of [
    { width: 320, height: 568 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await page
      .getByRole("button", { name: "Sign in", exact: true })
      .scrollIntoViewIfNeeded();
    await expect(
      page.getByRole("button", { name: "Sign in", exact: true }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({
      path: `.preview/login-${viewport.width}.png`,
      fullPage: true,
    });
  }
  console.log(
    "Preview smoke passed: activation, login, search, filter apply/cancel/reset, quantity validation/reset, both availability results, quote/history, logout guards, no backend requests.",
  );
} catch (error) {
  await page.screenshot({ path: ".preview/failure.png", fullPage: true });
  console.error(errors);
  throw error;
} finally {
  await browser.close();
}
