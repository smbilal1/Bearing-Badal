import { chromium, expect } from "@playwright/test";
import { spawn, execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync, mkdirSync, createWriteStream } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { mockBackend, RESET_TOKEN } from "./mock-backend.mjs";

const appPort = Number(process.env.TEST_PORT ?? 3101);
const backendPort = appPort + 1;
const origin = `http://127.0.0.1:${appPort}`;
mkdirSync(".qa", { recursive: true });
const fixture = await mockBackend(backendPort);
const log = createWriteStream(".qa/server.log");
const child = spawn(
  process.execPath,
  [
    path.resolve("node_modules/next/dist/bin/next"),
    "dev",
    "--hostname",
    "127.0.0.1",
    "--port",
    String(appPort),
  ],
  {
    env: {
      ...process.env,
      NODE_ENV: "development",
      BACKEND_URL: `http://127.0.0.1:${backendPort}`,
      APP_ORIGIN: origin,
      ADMIN_SESSION_SECRET: randomBytes(32).toString("hex"),
      NEXT_TELEMETRY_DISABLED: "1",
    },
    stdio: ["ignore", "pipe", "pipe"],
  },
);
child.stdout.pipe(log);
child.stderr.pipe(log);
let browser;
try {
  let ready = false;
  for (let attempt = 0; attempt < 100; attempt++) {
    if (child.exitCode !== null)
      throw new Error("Preview stopped. See .qa/server.log.");
    try {
      ready = (await fetch(`${origin}/login`)).ok;
    } catch {}
    if (ready) break;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  if (!ready) throw new Error("Preview did not start. See .qa/server.log.");
  const executablePath =
    process.env.PREVIEW_BROWSER_PATH ??
    [
      "C:/Program Files/Google/Chrome/Application/chrome.exe",
      "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    ].find(existsSync);
  browser = await chromium.launch({ executablePath });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const mutationHeaders = {
    Origin: origin,
    "X-Admin-Request": "1",
    "Content-Type": "application/json",
  };
  expect((await page.request.get(`${origin}/api/admin/options`)).status()).toBe(
    401,
  );
  await page.goto(`${origin}/overview`);
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible();
  await page.screenshot({ path: ".qa/login.png", fullPage: true });

  // Forgot password: request a link, then use it (an unknown link is refused).
  await page.getByRole("link", { name: "Forgot password?" }).click();
  await expect(
    page.getByRole("heading", { name: "Forgot password?" }),
  ).toBeVisible();
  await page.getByLabel("Email address").fill("admin@bearing.test");
  await page.getByRole("button", { name: "Send reset link" }).click();
  await expect(page.locator(".success-tick")).toContainText("Check your email");
  expect(fixture.state.resetRequests).toEqual(["admin@bearing.test"]);
  await page.screenshot({ path: ".qa/forgot-sent.png", fullPage: true });
  await page.goto(`${origin}/reset-password?token=not-a-real-reset-token-0000`);
  await page.getByLabel("New password", { exact: true }).fill("fresh password 22");
  await page
    .getByLabel("Repeat password", { exact: true })
    .fill("fresh password 22");
  await page.getByRole("button", { name: "Update password" }).click();
  await expect(page.getByRole("heading", { name: "Link expired" })).toBeVisible();
  await page.goto(`${origin}/reset-password?token=${RESET_TOKEN}`);
  await page.getByLabel("New password", { exact: true }).fill("fresh password 22");
  await page
    .getByLabel("Repeat password", { exact: true })
    .fill("different password");
  await page.getByRole("button", { name: "Update password" }).click();
  await expect(page.locator(".form-error")).toContainText("do not match");
  await page
    .getByLabel("Repeat password", { exact: true })
    .fill("fresh password 22");
  await page.getByRole("button", { name: "Update password" }).click();
  await expect(page.locator(".success-tick")).toContainText("Password updated");
  expect(fixture.state.passwordResets).toEqual(["fresh password 22"]);
  await page.waitForTimeout(1600); // let the tick animation finish for the screenshot
  await page.screenshot({ path: ".qa/reset-done.png", fullPage: true });
  await page.getByRole("link", { name: "Go to sign in" }).click();
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible();

  async function login(email) {
    await page.getByLabel("Email address").fill(email);
    await page
      .getByLabel("Password", { exact: true })
      .fill("portal-test-password");
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page.locator(".success-tick")).toContainText("Welcome back,");
    await expect(
      page.getByRole("heading", { name: /Good to see you/ }),
    ).toBeVisible();
  }
  await login("admin@bearing.test");
  await expect(
    page.getByRole("link", { name: /Awaiting approval/ }),
  ).toContainText("2");
  await expect.poll(() => fixture.state.refreshCount).toBe(1);
  expect(fixture.state.replayCount).toBe(0);
  const sessionCookie = (await context.cookies()).find(
    (cookie) => cookie.name === "bearing_admin_session",
  );
  expect(sessionCookie?.httpOnly).toBe(true);
  expect(sessionCookie?.sameSite).toBe("Strict");
  expect(await page.evaluate(() => document.cookie)).not.toContain(
    "bearing_admin_session",
  );
  expect(
    (
      await page.request.post(`${origin}/api/admin/brands`, {
        headers: { ...mutationHeaders, Origin: "https://evil.test" },
        data: { name: "Rejected" },
      })
    ).status(),
  ).toBe(403);
  expect(
    (await page.request.get(`${origin}/api/admin/not-an-endpoint`)).status(),
  ).toBe(404);
  await page.screenshot({ path: ".qa/overview.png", fullPage: true });

  // The overview is one request; a page visited before shows its rows at once (cache), even
  // when the backend answers slowly.
  expect(fixture.state.overviewCalls).toBeGreaterThan(0);
  fixture.state.delayMs = 600;
  const firstCustomer = page.getByRole("button", {
    name: "Open customer buyer0@atlas.test",
  });
  await page.getByRole("link", { name: "Customers", exact: true }).click();
  await expect(firstCustomer).toBeVisible();
  await page.getByRole("link", { name: "Overview", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: /Good to see you/ }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Customers", exact: true }).click();
  await expect(firstCustomer).toBeVisible({ timeout: 400 });
  fixture.state.delayMs = 0;

  await page.getByRole("link", { name: "Customers", exact: true }).click();
  await page
    .getByRole("button", { name: "Open customer buyer0@atlas.test" })
    .click();
  await page
    .getByRole("button", { name: "Approve account", exact: true })
    .click();
  await page
    .getByRole("dialog", { name: "Approve account", exact: true })
    .getByRole("button", { name: "Confirm", exact: true })
    .click();
  await expect
    .poll(() => fixture.state.customers[0].access_status)
    .toBe("approved");
  await expect(
    page
      .getByRole("dialog", { name: "Customer details" })
      .getByText("Approved", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Reset password", exact: true })
    .click();
  await page
    .getByRole("dialog", { name: "Reset password" })
    .getByRole("button", { name: "Confirm", exact: true })
    .click();
  await expect(
    page.getByText("TEST-SETUP-1234", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Done", exact: true }).click();
  await page
    .getByRole("dialog", { name: "Customer details" })
    .getByRole("button", { name: "Close dialog" })
    .click();
  await page.getByRole("button", { name: "Add customer", exact: true }).click();
  await page.getByLabel("Email address").fill("new@factory.test");
  await page.getByLabel("Company", { exact: true }).fill("New Factory");
  await page.getByRole("button", { name: "Create approved account" }).click();
  await expect(page.getByText("TEST-NEW-1234", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Done", exact: true }).click();

  await page.getByRole("link", { name: "Brands", exact: true }).click();
  await page.getByRole("button", { name: "Add brand" }).click();
  await page.getByLabel("Brand name").fill("FAG");
  await page.getByRole("button", { name: "Save changes", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Open FAG", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Stock & options", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Open 6205 · SKF", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Update stock & price", exact: true })
    .click();
  await page.getByLabel("Exact stock quantity").fill("55");
  await page.getByLabel("Price per piece (Rs)").fill("3950");
  await page.getByRole("button", { name: "Save changes", exact: true }).click();
  await expect.poll(() => fixture.state.options[0].stock).toBe(55);
  await expect.poll(() => fixture.state.options[0].price).toBe(3950);
  await page
    .getByRole("dialog", { name: "Option details" })
    .getByRole("button", { name: "Close dialog" })
    .click();

  // Data entry form: one stock-list row, no supplier, new brand created.
  await page
    .getByRole("button", { name: "New stock entry", exact: true })
    .click();
  await page.getByLabel("Bearing number / item").fill("6014-2Z NKE");
  await page.getByRole("textbox", { name: /^Brand/ }).fill("NKE");
  await page.getByLabel("Stock quantity").fill("14");
  await page.getByLabel("Price per piece (Rs)").fill("4000");
  await page.getByRole("button", { name: "Save entry", exact: true }).click();
  await expect
    .poll(() =>
      fixture.state.options.map((o) => [
        o.bearing_number,
        o.brand.name,
        o.supplier,
        o.stock,
        o.price,
      ]),
    )
    .toContainEqual(["6014-2Z", "NKE", null, 14, 4000]);
  await expect(page.getByText("Added 6014-2Z · NKE.")).toBeVisible();
  await page.screenshot({ path: ".qa/catalogue.png", fullPage: true });

  await page.getByRole("link", { name: "Quote requests", exact: true }).click();
  await page.getByRole("button", { name: "Open request BB-2026-0001" }).click();
  await expect(
    page.getByText("Email provider has not been configured.", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Update status", exact: true })
    .click();
  await page.getByLabel("New status").selectOption("quoted");
  await page.getByLabel("Internal note").fill("Replied by email.");
  await page.getByRole("button", { name: "Save changes", exact: true }).click();
  await expect.poll(() => fixture.state.quotes[0].status).toBe("quoted");
  await page
    .getByRole("dialog", { name: "BB-2026-0001", exact: true })
    .getByRole("button", { name: "Close dialog" })
    .click();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export CSV", exact: true }).click();
  const download = await downloadPromise;
  const csv = await readFile(await download.path(), "utf8");
  expect(csv.split("\r\n")).toHaveLength(31);
  expect(csv).toContain("'=HYPERLINK");
  await page.screenshot({ path: ".qa/quotes.png", fullPage: true });

  await page
    .getByRole("link", { name: "Catalogue imports", exact: true })
    .click();
  await page
    .getByLabel("Catalogue file")
    .setInputFiles({
      name: "invalid.csv",
      mimeType: "text/csv",
      buffer: Buffer.from(
        "bearing_number,brand,supplier,stock\n6205,Unknown,Precision Supply Co.,20",
      ),
    });
  await expect(
    page.getByText("Brand does not exist.", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Apply import" }),
  ).toBeDisabled();
  await page
    .getByRole("dialog", { name: "invalid.csv" })
    .getByRole("button", { name: "Close dialog" })
    .click();
  await page
    .getByLabel("Catalogue file")
    .setInputFiles({
      name: "conflict.csv",
      mimeType: "text/csv",
      buffer: Buffer.from(
        "bearing_number,brand,supplier,stock\n6205,SKF,Precision Supply Co.,20",
      ),
    });
  await page.getByRole("button", { name: "Apply import", exact: true }).click();
  await page
    .getByRole("dialog", { name: "Apply catalogue import" })
    .getByRole("button", { name: "Confirm", exact: true })
    .click();
  await expect(
    page.getByText(
      "The import was not applied because validation changed. Close this confirmation and review the updated errors.",
      { exact: true },
    ),
  ).toBeVisible();
  await page
    .getByRole("dialog", { name: "Apply catalogue import" })
    .getByRole("button", { name: "Cancel", exact: true })
    .click();
  await expect(
    page.getByText("Brand was deactivated after preview.", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("dialog", { name: "conflict.csv" })
    .getByRole("button", { name: "Close dialog" })
    .click();
  await page
    .getByLabel("Catalogue file")
    .setInputFiles({
      name: "catalogue.csv",
      mimeType: "text/csv",
      buffer: Buffer.from(
        "bearing_number,brand,supplier,stock\n6205,SKF,Precision Supply Co.,20",
      ),
    });
  await page.getByRole("button", { name: "Apply import", exact: true }).click();
  await page
    .getByRole("dialog", { name: "Apply catalogue import" })
    .getByRole("button", { name: "Confirm", exact: true })
    .click();
  await expect.poll(() => fixture.state.imports[0].status).toBe("applied");
  await page
    .getByRole("button", { name: "Revert import", exact: true })
    .click();
  await page
    .getByRole("dialog", { name: "Revert catalogue import" })
    .getByRole("button", { name: "Confirm", exact: true })
    .click();
  await expect.poll(() => fixture.state.imports[0].status).toBe("reverted");
  await page
    .getByRole("dialog", { name: "catalogue.csv" })
    .getByRole("button", { name: "Close dialog" })
    .click();

  await page.getByRole("link", { name: "App settings", exact: true }).click();
  await page.getByLabel("New minimum version").fill("1.1.0");
  await page.getByRole("button", { name: "Update minimum version" }).click();
  await page
    .getByRole("dialog", { name: "Update minimum app version" })
    .getByRole("button", { name: "Confirm", exact: true })
    .click();
  await expect.poll(() => fixture.state.version).toBe("1.1.0");

  // Settings > Change password: needs the current password.
  await page.getByLabel("Current password", { exact: true }).fill("wrong one!!");
  await page.getByLabel("New password", { exact: true }).fill("newer password 33");
  await page
    .getByLabel("Repeat new password", { exact: true })
    .fill("newer password 33");
  await page.getByRole("button", { name: "Update password" }).click();
  await expect(page.locator(".form-error")).toContainText(
    "current password is incorrect",
  );
  await page
    .getByLabel("Current password", { exact: true })
    .fill("portal-test-password");
  await page.getByRole("button", { name: "Update password" }).click();
  await expect(page.locator(".success-tick")).toContainText("Password changed");
  expect(fixture.state.passwordChanges).toEqual([
    { role: "admin", password: "newer password 33" },
  ]);
  await page.waitForTimeout(1600);
  await page.screenshot({ path: ".qa/password-changed.png", fullPage: true });
  await page.getByRole("button", { name: "Done", exact: true }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Customers", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "People behind the requests." }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Customers", exact: true }),
  ).not.toBeInViewport();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({ path: ".qa/mobile.png", fullPage: true });
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Welcome back." }),
  ).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 1000 });
  await login("staff@bearing.test");
  await page.getByRole("link", { name: "Customers", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Add customer", exact: true }),
  ).toHaveCount(0);
  expect(
    (
      await page.request.post(`${origin}/api/admin/brands`, {
        headers: mutationHeaders,
        data: { name: "Forbidden" },
      })
    ).status(),
  ).toBe(403);
  await expect(
    page.getByRole("link", { name: "Catalogue imports", exact: true }),
  ).toHaveCount(0);
  await page.goto(`${origin}/imports`);
  await expect(
    page.getByText("Catalogue imports are available to administrators only."),
  ).toBeVisible();
  expect(errors).toEqual([]);
  console.log(
    "Admin portal passed: auth and rotation, forgot/reset/change password with success tick, cookie/CSRF security, role enforcement, approvals/setup codes, catalogue/stock edits, request status/history, paginated CSV, import preview/apply/revert, settings and mobile navigation.",
  );
} finally {
  await browser?.close();
  if (child.pid && child.exitCode === null) {
    if (process.platform === "win32") {
      try {
        execFileSync("taskkill.exe", ["/PID", String(child.pid), "/T", "/F"], {
          stdio: "ignore",
        });
      } catch {}
    } else child.kill("SIGTERM");
  }
  fixture.server.closeAllConnections();
  await new Promise((resolve) => fixture.server.close(resolve));
  log.end();
}
