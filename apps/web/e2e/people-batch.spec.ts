import { expect, test, type Page } from "@playwright/test";

import { format, loginAs, m } from "./helpers";

// Seed data of apps/api: five people share this name, one of them has left the company.
const SHARED_NAME = "Nguyễn Minh Quân";
const PEOPLE_WITH_SHARED_NAME = 5;
const ENGINEER = { id: "E006", token: `${SHARED_NAME} (E006)` };
const SALES = { id: "E008", email: "quan.nguyen3@acme.vn" };
const QA = { id: "E009", token: `${SHARED_NAME} (E009)` };

// The status badge shows the code itself.
const EXECUTED = "EXECUTED";

const message = (page: Page) => page.locator("#message");
const chips = (page: Page) => page.locator('[data-slot="person-chip"]');

async function pasteIntoMessage(page: Page, text: string): Promise<void> {
  await message(page).evaluate((textarea, pasted) => {
    const clipboardData = new DataTransfer();
    clipboardData.setData("text", pasted);
    textarea.dispatchEvent(new ClipboardEvent("paste", { clipboardData, bubbles: true, cancelable: true }));
  }, text);
}

test("assistant: a column of employee IDs from a spreadsheet becomes named people", async ({ page }) => {
  await loginAs(page, "HR_MANAGER");
  await page.goto("/assistant");
  await message(page).focus();
  await pasteIntoMessage(page, `${ENGINEER.id}\n${QA.id}\n`);

  await expect(message(page)).toHaveValue(`${ENGINEER.token}, ${QA.token}`);
  await expect(chips(page)).toHaveCount(2);

  // Backspace takes the whole person, never half an ID.
  await message(page).press("End");
  await message(page).press("Backspace");
  await expect(message(page)).toHaveValue(`${ENGINEER.token}, `);
});

test("several people: pick with @, settle a shared name, submit and approve together", async ({ page }) => {
  await loginAs(page, "HR_MANAGER");
  await page.goto("/assistant");
  await message(page).pressSequentially("Cho @nguyen minh quan");
  await expect(page.getByRole("option")).toHaveCount(PEOPLE_WITH_SHARED_NAME);
  await page.getByRole("option", { name: QA.id }).click();
  await expect(chips(page)).toHaveText(QA.token);
  await message(page).pressSequentially(`nghỉ việc, chuyển ${SHARED_NAME} sang Tech Lead`);
  await page.getByRole("button", { name: m.assistant.submit }).click();

  // The picked person is ready; the typed name fits several people, so the agent asks instead of guessing.
  const rows = page.getByRole("list", { name: m.agentRun.people }).locator("> li");
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(0).getByText(m.agentRun.outcome.DRAFT_CREATED)).toBeVisible();
  await expect(rows.nth(1).getByText(m.agentRun.clarification.EMPLOYEE_AMBIGUOUS)).toBeVisible();
  await expect(page.getByRole("button", { name: format(m.agentRun.submitRequests, { count: 1 }) })).toBeEnabled();

  await rows.nth(1).getByRole("button", { name: SALES.email }).click();
  await expect(rows.nth(1).getByText(m.agentRun.outcome.DRAFT_CREATED)).toBeVisible();
  await expect(rows.nth(1).getByText(SALES.id, { exact: true })).toBeVisible();

  const links = page.getByRole("article").getByRole("link");
  await expect(links).toHaveCount(2);
  const requestIds = (await links.evaluateAll((all) => all.map((link) => link.getAttribute("href")))).map(
    (href) => href?.split("/").pop() ?? "",
  );
  await page.getByRole("button", { name: format(m.agentRun.submitRequests, { count: 2 }) }).click();
  await expect(page.getByText(format(m.agentRun.submitted, { count: 2 }))).toBeVisible();

  // HR sees the requests but has nothing to select them with.
  await page.goto("/requests");
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await expect(page.getByRole("checkbox")).toHaveCount(0);

  await loginAs(page, "IT_ADMIN");
  for (const id of requestIds) {
    await page.getByRole("checkbox", { name: format(m.requests.batch.select, { id, name: SHARED_NAME }) }).click();
  }
  const approve = format(m.requests.batch.approve, { count: 2 });
  await page.getByRole("button", { name: approve }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: approve }).click();
  await expect(page.getByText(format(m.requests.batch.approved, { count: 2 }))).toBeVisible();
  for (const id of requestIds) {
    await expect(page.getByRole("row").filter({ hasText: id }).getByText(EXECUTED)).toBeVisible();
  }
});
