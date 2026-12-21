import { expect, test } from "@playwright/test";

import { loginAs, m } from "./helpers";

// Seed data of apps/api (app/services/seed.py).
const ACCOUNTANT = /Lê Minh Châu/;
const ACCOUNTANT_WITHOUT_ACCENTS = "chau le";
const NO_MATCH = "khong-co-ai-ten-nay";

test("request form: a person is found by typing part of the name without accents", async ({ page }) => {
  await loginAs(page, "HR_MANAGER");
  await page.goto("/requests/new");
  await page.locator("#employee_id").click();

  const search = page.getByPlaceholder(m.requestForm.employeeSearch);
  await search.fill(NO_MATCH);
  await expect(page.getByText(m.requestForm.employeeNoMatch)).toBeVisible();

  await search.fill(ACCOUNTANT_WITHOUT_ACCENTS);
  await expect(page.getByRole("option")).toHaveCount(1);
  await expect(page.getByRole("option", { name: ACCOUNTANT })).toBeVisible();
  await search.press("Enter");
  await expect(search).toBeHidden();
  await expect(page.locator("#employee_id")).toContainText(ACCOUNTANT);
});

test("audit log: the server searches, and clearing the search brings everything back", async ({ page }) => {
  await loginAs(page, "IT_ADMIN");
  await page.goto("/audit-logs");
  const rows = page.locator("tbody tr");
  await expect(rows.first()).toBeVisible();

  const search = page.getByPlaceholder(m.auditLogs.search);
  await search.fill(NO_MATCH);
  await expect(page.getByText(m.search.noResultsTitle)).toBeVisible();
  await expect(rows).toHaveCount(0);

  await search.fill("");
  await expect(rows.first()).toBeVisible();
});
