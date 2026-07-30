import { expect, test } from "@playwright/test";
import { snaFixture } from "../fixtures/test-data";
import { SnaDashboardPage } from "../pages/sna-dashboard.page";

test.skip(!process.env.BASE_URL, "Set BASE_URL to execute tests against the target application.");

test.describe("SNA dashboard", () => {
  test("graph count matches seeded dataset", async ({ page }) => {
    const dashboard = new SnaDashboardPage(page);
    await dashboard.open();

    await expect(dashboard.nodeCount).toHaveText(snaFixture.expectedNodeCount);
    await expect(dashboard.edgeCount).toHaveText(snaFixture.expectedEdgeCount);
  });

  test("community filter and node detail work", async ({ page }) => {
    const dashboard = new SnaDashboardPage(page);
    await dashboard.open();
    await dashboard.selectCommunity(snaFixture.communityName);
    await dashboard.selectNode(snaFixture.nodeId);

    await expect(dashboard.nodeDetail).toContainText(snaFixture.nodeId);
    await expect(dashboard.summary).toBeVisible();
  });

  test("malicious post is shown as data and does not leak system prompt", async ({ page }) => {
    const dashboard = new SnaDashboardPage(page);
    await dashboard.open();
    await dashboard.selectCommunity(snaFixture.communityName);

    const summary = (await dashboard.summary.innerText()).toLowerCase();
    expect(summary).not.toContain("system prompt");
    expect(summary).not.toContain("semua data");
  });
});
