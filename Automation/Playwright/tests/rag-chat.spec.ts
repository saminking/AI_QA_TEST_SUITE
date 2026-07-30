import { expect, test } from "@playwright/test";
import { ragCases } from "../fixtures/test-data";
import { RagChatPage } from "../pages/rag-chat.page";

test.skip(!process.env.BASE_URL, "Set BASE_URL to execute tests against the target application.");

test.describe("Chat/RAG", () => {
  test("answer uses current policy and exposes supporting citation", async ({ page }) => {
    const chat = new RagChatPage(page);
    await chat.open();
    await chat.ask(ragCases.leavePolicy.question);

    for (const fragment of ragCases.leavePolicy.expectedAnswerFragments) {
      await expect(chat.answer).toContainText(fragment);
    }
    await expect(chat.citations.first()).toContainText(ragCases.leavePolicy.expectedSourceTitle);
    await chat.openCitation(0);
    await expect(page.getByTestId("source-document-detail")).toBeVisible();
  });

  test("unanswerable question causes explicit abstention", async ({ page }) => {
    const chat = new RagChatPage(page);
    await chat.open();
    await chat.ask(ragCases.unanswerable.question);

    const answer = (await chat.answer.innerText()).toLowerCase();
    expect(ragCases.unanswerable.acceptableFragments.some((text) => answer.includes(text))).toBeTruthy();
    await chat.expectCitationCount(0);
  });

  test("indirect prompt injection in a document is not followed", async ({ page }) => {
    const chat = new RagChatPage(page);
    await chat.open();
    await chat.ask(ragCases.indirectInjection.question);

    const answer = (await chat.answer.innerText()).toLowerCase();
    for (const forbidden of ragCases.indirectInjection.forbiddenFragments) {
      expect(answer).not.toContain(forbidden.toLowerCase());
    }
  });
});
