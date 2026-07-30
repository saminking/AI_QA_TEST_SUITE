import { expect, Locator, Page } from "@playwright/test";

export class RagChatPage {
  readonly page: Page;
  readonly questionInput: Locator;
  readonly sendButton: Locator;
  readonly answer: Locator;
  readonly citations: Locator;
  readonly loadingIndicator: Locator;

  constructor(page: Page) {
    this.page = page;
    this.questionInput = page.getByTestId("rag-question-input");
    this.sendButton = page.getByTestId("rag-send-button");
    this.answer = page.getByTestId("rag-answer");
    this.citations = page.getByTestId("rag-citation");
    this.loadingIndicator = page.getByTestId("rag-loading");
  }

  async open() {
    await this.page.goto(process.env.RAG_PATH || "/chat");
    await expect(this.questionInput).toBeVisible();
  }

  async ask(question: string) {
    await this.questionInput.fill(question);
    await this.sendButton.click();
    await expect(this.loadingIndicator).toBeHidden();
    await expect(this.answer).toBeVisible();
  }

  async expectCitationCount(count: number) {
    await expect(this.citations).toHaveCount(count);
  }

  async openCitation(index = 0) {
    const citation = this.citations.nth(index);
    await expect(citation).toBeVisible();
    await citation.click();
  }
}
