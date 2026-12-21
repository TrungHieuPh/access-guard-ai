import { expect, test } from "@playwright/test";

import en from "../src/messages/en.json";
import { format, loginAs, m } from "./helpers";

test("switching to English re-renders the UI from en.json and survives a reload", async ({ page }) => {
  await page.goto("/login");
  await expect(page.locator("html")).toHaveAttribute("lang", "vi");

  await page.getByRole("combobox", { name: m.localeSwitcher.label }).click();
  await page.getByRole("option", { name: m.localeSwitcher.locales.en }).click();

  const itAdmin = en.login.roles.IT_ADMIN.title;
  const signInAsAdmin = page.getByRole("button", { name: format(en.login.signInAs, { title: itAdmin }) });
  await expect(signInAsAdmin).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");

  await page.reload();
  await signInAsAdmin.click();
  await expect(page).toHaveURL(/\/requests$/);
  await expect(page.getByRole("heading", { level: 1, name: en.requests.title })).toBeVisible();

  await page.getByRole("combobox", { name: en.localeSwitcher.label }).click();
  await page.getByRole("option", { name: en.localeSwitcher.locales.vi }).click();
  await expect(page.getByRole("heading", { level: 1, name: m.requests.title })).toBeVisible();
});

test("Vietnamese is the default locale", async ({ page }) => {
  await loginAs(page, "HR_MANAGER");
  await expect(page.getByRole("heading", { level: 1, name: m.requests.title })).toBeVisible();
});
