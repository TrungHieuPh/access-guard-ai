import { expect, test } from "@playwright/test";

import { approveAndExecute, dryRunAndSubmit, format, loginAs, m } from "./helpers";

// Seed data of apps/api: E004 left the company but still holds GitHub and Jira access.
const GHOST_EMPLOYEE = "Võ Thanh Tùng";

test("ghost account: remediation request from the alert closes the alerts once executed", async ({ page }) => {
  await loginAs(page, "IT_ADMIN");
  await page.goto("/alerts");

  const ghostTitle = format(m.alerts.itemTitle, { kind: m.alerts.kind.GHOST_ACCOUNT, name: GHOST_EMPLOYEE });
  const ghostAlerts = page.locator('[data-slot="item"]').filter({ hasText: ghostTitle });
  await expect(ghostAlerts).toHaveCount(2);
  await ghostAlerts.first().getByRole("button", { name: m.alerts.remediate }).click();
  await expect(page).toHaveURL(/\/requests\/[^/]+$/);

  await dryRunAndSubmit(page);
  await approveAndExecute(page);

  await page.goto("/alerts");
  await expect(ghostAlerts.getByText(m.alerts.resolved)).toHaveCount(2);
});
