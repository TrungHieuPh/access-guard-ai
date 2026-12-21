import { expect, test } from "@playwright/test";

import { approveAndExecute, dryRunAndSubmit, loginAs, m, openRequest, pickOption } from "./helpers";

// Seed data of apps/api (app/services/seed.py).
const OFFBOARDED_ENGINEER = /Hoàng Gia Huy/;
const ACCOUNTANT = /Lê Minh Châu/;

test("offboarding: HR creates the request, IT Admin approves, audit log records it", async ({ page }) => {
  await loginAs(page, "HR_MANAGER");
  await page.goto("/requests/new");
  await page.getByRole("radio", { name: m.requestType.OFFBOARDING }).click();
  await pickOption(page, "employee_id", OFFBOARDED_ENGINEER);
  await page.locator("#reason").fill("E2E offboarding");
  await page.getByRole("button", { name: m.requestForm.submit }).click();

  const requestId = await dryRunAndSubmit(page);
  await expect(page.getByText(m.actionBar.awaitingAdmin)).toBeVisible();

  await loginAs(page, "IT_ADMIN");
  await openRequest(page, requestId);
  await approveAndExecute(page);

  await page.goto("/audit-logs");
  await expect(page.getByText(requestId).first()).toBeVisible();
});

test("a CRITICAL SoD conflict disables approval (Accountant to Finance Manager keeping old access)", async ({ page }) => {
  await loginAs(page, "HR_MANAGER");
  await page.goto("/requests/new");
  await page.getByRole("radio", { name: m.requestType.INTERNAL_TRANSFER }).click();
  await pickOption(page, "employee_id", ACCOUNTANT);
  await pickOption(page, "to_department", "Finance");
  await pickOption(page, "to_title", "Finance Manager");
  await page.locator("#handover_keep_old_access").check();
  await page.getByRole("button", { name: m.requestForm.submit }).click();

  const requestId = await dryRunAndSubmit(page);

  await loginAs(page, "IT_ADMIN");
  await openRequest(page, requestId);
  await expect(page.getByRole("button", { name: m.actionBar.approve })).toBeDisabled();
  await expect(page.getByText(m.actionBar.blockedBySod)).toBeVisible();
});
