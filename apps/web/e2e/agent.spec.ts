import { expect, test } from "@playwright/test";

import { format, loginAs, m } from "./helpers";

// The E2E API runs without an LLM key, so the rule-based planner answers (deterministic).
const PROMOTE_KEEPING_OLD_ACCESS = "Chuyển Lê Minh Châu lên Finance Manager, giữ quyền cũ 30 ngày để bàn giao";
const AVOIDED_RULE = "SOD-001";

test("assistant: a free-text request becomes a draft that avoids the CRITICAL conflict", async ({ page }) => {
  await loginAs(page, "HR_MANAGER");
  await page.goto("/assistant");
  await page.locator("#message").fill(PROMOTE_KEEPING_OLD_ACCESS);
  await page.getByRole("button", { name: m.assistant.submit }).click();

  const result = page.getByRole("article");
  await expect(result.getByText(m.agentRun.outcome.DRAFT_CREATED)).toBeVisible();
  await expect(result.getByText(format(m.agentRun.avoidedDescription, { rules: AVOIDED_RULE }))).toBeVisible();
  await expect(result.getByText(m.sod.noneTitle)).toBeVisible();

  // Steps read as words, not as the raw data of the tool call.
  await result.getByRole("button", { name: m.agentTool.find_employee.name }).click();
  await expect(result.getByText(format(m.agentStep.foundEmployees, { count: 1 }))).toBeVisible();
  await expect(result.getByText("full_name")).toHaveCount(0);

  // The agent stops at a draft: submitting and approving stay with people.
  await result.getByRole("link").click();
  await expect(page).toHaveURL(/\/requests\/[^/]+$/);
  await expect(page.getByRole("button", { name: m.actionBar.dryRun })).toBeVisible();
});

test("agent management: HR only views, IT Admin turns the agent off and on again", async ({ page }) => {
  await loginAs(page, "HR_MANAGER");
  await page.goto("/agent");
  await expect(page.getByText(m.agentAdmin.readOnlyTitle)).toBeVisible();
  await expect(page.locator("#is_enabled")).toBeDisabled();
  await expect(page.getByRole("button", { name: m.agentAdmin.save })).toHaveCount(0);

  await loginAs(page, "IT_ADMIN");
  await page.goto("/agent");
  const enabledSwitch = page.locator("#is_enabled");
  const save = page.getByRole("button", { name: m.agentAdmin.save });
  await enabledSwitch.click();
  await save.click();
  await expect(page.getByText(m.agentAdmin.saved)).toBeVisible();

  await page.goto("/assistant");
  await expect(page.getByText(m.assistant.disabledTitle)).toBeVisible();

  await page.goto("/agent");
  await expect(enabledSwitch).not.toBeChecked();
  await enabledSwitch.click();
  await save.click();
  await expect(page.getByText(m.agentAdmin.saved)).toBeVisible();
  await page.goto("/assistant");
  await expect(page.locator("#message")).toBeVisible();
});
