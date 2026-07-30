import { expect, Locator, Page } from "@playwright/test";

export class SnaDashboardPage {
  readonly page: Page;
  readonly graph: Locator;
  readonly nodeCount: Locator;
  readonly edgeCount: Locator;
  readonly communityFilter: Locator;
  readonly nodeDetail: Locator;
  readonly summary: Locator;

  constructor(page: Page) {
    this.page = page;
    this.graph = page.getByTestId("sna-graph");
    this.nodeCount = page.getByTestId("sna-node-count");
    this.edgeCount = page.getByTestId("sna-edge-count");
    this.communityFilter = page.getByTestId("sna-community-filter");
    this.nodeDetail = page.getByTestId("sna-node-detail");
    this.summary = page.getByTestId("sna-community-summary");
  }

  async open() {
    await this.page.goto(process.env.SNA_PATH || "/sna");
    await expect(this.graph).toBeVisible();
  }

  async selectCommunity(name: string) {
    await this.communityFilter.selectOption({ label: name });
  }

  async selectNode(nodeId: string) {
    await this.page.getByTestId(`sna-node-${nodeId}`).click();
    await expect(this.nodeDetail).toBeVisible();
  }
}
