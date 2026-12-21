import { expect, type Page } from "@playwright/test";

import messages from "../src/messages/vi.json";

// Specs select by the same catalog the UI renders, so copy changes never break them.
export const m = messages;

/** Fills `{name}` placeholders of a simple ICU message (no plural/select in the catalog). */
export const format = (message: string, values: Record<string, string | number>) =>
  message.replace(/\{(\w+)\}/g, (placeholder, key: string) => String(values[key] ?? placeholder));

export type DemoRole = keyof typeof messages.login.roles;

export async function loginAs(page: Page, role: DemoRole): Promise<void> {
  await page.goto("/login");
  const title = m.login.roles[role].title;
  await page.getByRole("button", { name: format(m.login.signInAs, { title }) }).click();
  await expect(page).toHaveURL(/\/requests$/);
}

export async function pickOption(page: Page, triggerId: string, optionName: string | RegExp): Promise<void> {
  await page.locator(`#${triggerId}`).click();
  await page.getByRole("option", { name: optionName }).click();
}

export async function openRequest(page: Page, requestId: string): Promise<void> {
  await page.goto(`/requests/${requestId}`);
  await expect(page.getByRole("heading", { level: 1, name: requestId })).toBeVisible();
}

/** Runs dry-run then submits for HITL; returns the request id from the detail URL. */
export async function dryRunAndSubmit(page: Page): Promise<string> {
  await page.getByRole("button", { name: m.actionBar.dryRun }).click();
  const submit = page.getByRole("button", { name: m.actionBar.submit });
  await submit.click();
  await expect(submit).toBeHidden();
  const requestId = page.url().split("/").pop();
  if (!requestId) throw new Error(`Cannot read the request id from ${page.url()}`);
  return requestId;
}

export async function approveAndExecute(page: Page): Promise<void> {
  await page.getByRole("button", { name: m.actionBar.approve }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: m.actionBar.approve }).click();
  await expect(page.getByRole("button", { name: m.actionBar.rollback })).toBeVisible();
}
