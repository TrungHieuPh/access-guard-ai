import { expect, test, type Page } from "@playwright/test";

import { format, loginAs, m } from "./helpers";

const t = m.accessPolicy;
const NEW_RULE = { id: "SOD-013", title: "Viết code và tự đóng ticket" };
const DISABLED_RULE = "SOD-005";
const CHANGE_NOTE = "Kiểm toán yêu cầu tách viết code và quản lý ticket";
const IMPACT_NOTE = "Đã xem ảnh hưởng tới Engineering";

const openVersion = (page: Page, version: number) =>
  expect(page.getByText(format(t.activeTitle, { number: version }))).toBeVisible();

const ruleRow = (page: Page, ruleId: string) => page.getByRole("button", { name: new RegExp(`^${ruleId}`) });

async function fillSide(page: Page, side: "first" | "second", system: string, resource: string, permission: string) {
  await page.locator(`#${side}-system`).click();
  await page.getByRole("option", { name: system }).click();
  await page.locator(`#${side}-resources`).fill(resource);
  await page.locator(`#${side}-permission`).fill(permission);
}

async function confirmWithNote(page: Page, action: "submit" | "approve" | "reject", note: string) {
  await page.getByRole("button", { name: t.open[action], exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("textbox").fill(note);
  await dialog.getByRole("button", { name: t.noteDialog[action].confirm, exact: true }).click();
  await expect(dialog).toBeHidden();
}

// The tests continue one story on the shared backend: draft, approve, restore.
test.describe.configure({ mode: "serial" });

test("IT Admin drafts a rule, sees who it affects and cannot approve it alone", async ({ page }) => {
  await loginAs(page, "IT_ADMIN");
  await page.goto("/policy");
  await openVersion(page, 1);

  await page.getByRole("button", { name: t.addSodRule }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: t.saveToDraft }).click();
  await expect(dialog.getByText(t.form.requiredText).first()).toBeVisible();

  await dialog.locator("#title").fill(NEW_RULE.title);
  await fillSide(page, "first", "GitHub", "Team engineering", "Write");
  await fillSide(page, "second", "Jira", "Project ENG", "Developr");
  await expect(dialog.getByText(t.form.unknownPermission)).toBeVisible();
  await dialog.locator("#second-permission").fill("Developer");
  await expect(dialog.getByText(t.form.unknownPermission)).toBeHidden();
  await dialog.locator("#risk").fill("Một người tự làm rồi tự xác nhận hoàn thành.");
  await dialog.locator("#remediation").fill("Để trưởng nhóm đóng ticket.");
  await dialog.getByRole("button", { name: t.saveToDraft }).click();
  await expect(dialog).toBeHidden();

  await expect(page.getByText(format(t.open.draftTitle, { number: 2 })).first()).toBeVisible();
  await expect(page.getByText(t.impact.baselineConflicts)).toBeVisible();
  // No employee is listed: an earlier spec offboarded the only engineer who held both permissions.
  await expect(page.getByText(`Engineering / Software Engineer, ${NEW_RULE.id}`)).toBeVisible();

  // A rule in force can be switched off but not removed.
  await ruleRow(page, DISABLED_RULE).click();
  await expect(page.getByRole("button", { name: `${t.remove}: ${DISABLED_RULE}` })).toHaveCount(0);
  await page.getByRole("button", { name: `${t.disable}: ${DISABLED_RULE}` }).click();
  await expect(ruleRow(page, DISABLED_RULE)).toContainText(t.disabled);

  await confirmWithNote(page, "submit", CHANGE_NOTE);
  await expect(page.getByText(t.open.secondPersonHint)).toBeVisible();
  await expect(page.getByRole("button", { name: t.open.approve, exact: true })).toHaveCount(0);
  await openVersion(page, 1);
});

test("HR Manager reviews the change and it applies at once", async ({ page }) => {
  await loginAs(page, "HR_MANAGER");
  await page.goto("/policy");
  await expect(page.getByText(format(t.open.reason, { note: CHANGE_NOTE }))).toBeVisible();
  await expect(page.getByRole("button", { name: t.addSodRule })).toHaveCount(0);
  // Still the rules in force: the new one is only in the panel above.
  await expect(ruleRow(page, NEW_RULE.id)).toHaveCount(0);

  await confirmWithNote(page, "approve", IMPACT_NOTE);
  await expect(page.getByText(format(t.done.approve, { number: 2 }))).toBeVisible();
  await openVersion(page, 2);
  await expect(ruleRow(page, NEW_RULE.id)).toBeVisible();

  await page.goto("/audit-logs");
  await expect(page.getByText("APPROVE_POLICY").first()).toBeVisible();
});

test("an old version comes back as a draft that can be discarded", async ({ page }) => {
  await loginAs(page, "IT_ADMIN");
  await page.goto("/policy");
  await page.getByRole("tab", { name: t.tabs.history }).click();
  await page.getByRole("button", { name: format(t.history.versionName, { number: 1 }), exact: true }).click();
  const detail = page.getByRole("dialog");
  await detail.getByRole("button", { name: t.history.restore }).click();
  await expect(page.getByText(format(t.open.restoredFrom, { number: 1 }))).toBeVisible();
  await openVersion(page, 2);
  await page.keyboard.press("Escape");
  await expect(detail).toBeHidden();

  await page.getByRole("button", { name: t.open.discard }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: t.open.discard }).click();
  await expect(page.getByText(format(t.done.discard, { number: 3 }))).toBeVisible();
  await openVersion(page, 2);
});
