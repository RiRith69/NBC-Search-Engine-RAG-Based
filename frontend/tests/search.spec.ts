import { test, expect, type Page } from "@playwright/test";

const ready = {
  api: "ok",
  mode: "hybrid",
  database: "connected",
  pgvector: true,
  search_available: true,
};
const mock = {
  rank: 1,
  document_id: "X",
  document_title: "Fixture title",
  page_number: 12,
  chunk_id: 0,
  prakas_no: "Example 01",
  chunk_text: "Quoted source text. ".repeat(50),
  source_filename: "fixture.pdf",
  source_url: "https://www.nbc.gov.kh/example.pdf#page=12",
  rrf_score: 0.031,
};
const result = {
  query: "loan",
  mode: "hybrid",
  total_results: 1,
  results: [mock],
};
const ask = (page: Page) =>
  page.getByRole("textbox", { name: "Ask a question" });
const send = (page: Page) =>
  page.getByRole("button", { name: "Send question" });
async function open(page: Page) {
  await page.route("**/api/v1/health", (r) => r.fulfill({ json: ready }));
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: /Hybrid search/ }),
  ).toBeVisible();
}

test("welcome, disabled send, suggested question and line break", async ({
  page,
}) => {
  await open(page);
  await expect(
    page.getByRole("heading", { name: "NBC Search Engine" }),
  ).toBeVisible();
  await expect(send(page)).toBeDisabled();
  await ask(page).fill("   ");
  await expect(send(page)).toBeDisabled();
  await page.getByRole("button", { name: /minimum liquidity/ }).click();
  await expect(ask(page)).toHaveValue(/liquidity/);
  await ask(page).press("End");
  await ask(page).press("Shift+Enter");
  await expect(ask(page)).toHaveValue(/\n/);
  await expect(send(page)).toBeEnabled();
});

test("Enter submits once, shows loading, original metadata and expandable text", async ({
  page,
}) => {
  let calls = 0;
  let finish!: () => void;
  const wait = new Promise<void>((resolve) => {
    finish = resolve;
  });
  await page.route("**/api/v1/search", async (r) => {
    calls++;
    expect(r.request().postDataJSON()).toEqual({ query: "loan", top_k: 3 });
    await wait;
    await r.fulfill({ json: result });
  });
  await open(page);
  await page.getByLabel("Maximum passages").selectOption("3");
  await ask(page).fill("loan");
  await ask(page).press("Enter");
  await expect(page.getByText("Searching documents…")).toBeVisible();
  await ask(page).fill("second");
  await expect(send(page)).toBeDisabled();
  await ask(page).press("Enter");
  finish();
  const card = page.getByRole("article");
  await expect(card).toContainText("[1] Fixture title – Page 12");
  await expect(
    page.getByRole("link", { name: /Browse all NBC Prakas/ }),
  ).toHaveAttribute(
    "href",
    "https://www.nbc.gov.kh/en/legislation/prakas-new",
  );
  for (const field of [
    "Prakas Example 01",
    "fixture.pdf",
    "Chunk 0",
    "RRF 0.031",
    "Document X",
  ]) {
    await expect(card).toContainText(field);
  }
  await expect(card).not.toContainText("%");
  await card.getByText("Show full passage").click();
  await expect(card.locator("blockquote")).toHaveText(mock.chunk_text);
  await card.getByText("Show less").click();
  expect(calls).toBe(1);
});

test("empty results, new chat and previous questions", async ({ page }) => {
  await page.route("**/api/v1/search", (r) =>
    r.fulfill({ json: { ...result, results: [], total_results: 0 } }),
  );
  await open(page);
  await ask(page).fill("missing");
  await send(page).click();
  await expect(page.getByText(/No matching passages/)).toBeVisible();
  await ask(page).fill("again");
  await send(page).click();
  await expect(page.getByText(/No matching passages/)).toHaveCount(2);
  await page.getByRole("button", { name: "New chat" }).click();
  await expect(
    page.getByRole("heading", { name: "NBC Search Engine" }),
  ).toBeVisible();
  await page.getByRole("navigation").getByText("missing").click();
  await expect(page.locator(".question")).toHaveText(["missing", "again"]);
  await page.getByRole("button", { name: "Delete chat" }).click();
  await expect(page.getByText("Your searches will appear here.")).toBeVisible();
});

test("chat history and citations survive a page reload", async ({ page }) => {
  await page.route("**/api/v1/search", (r) => r.fulfill({ json: result }));
  await open(page);
  await ask(page).fill("loan");
  await send(page).click();
  await expect(page.getByRole("article")).toContainText("Fixture title");
  await expect(
    page.getByRole("link", { name: "fixture.pdf" }),
  ).toHaveAttribute("href", "https://www.nbc.gov.kh/example.pdf#page=12");

  await page.reload();
  await expect(page.getByRole("navigation").getByText("loan")).toBeVisible();
  await page.getByRole("navigation").getByText("loan").click();
  await expect(page.getByRole("article")).toContainText("Fixture title");
  await expect(
    page.getByRole("link", { name: "fixture.pdf" }),
  ).toHaveAttribute("href", "https://www.nbc.gov.kh/example.pdf#page=12");
});

test("safe service error and retry", async ({ page }) => {
  let count = 0;
  await page.route("**/api/v1/search", (r) =>
    count++ === 0
      ? r.fulfill({ status: 503, body: "secret backend details" })
      : r.fulfill({ json: result }),
  );
  await open(page);
  await ask(page).fill("Capital");
  await send(page).click();
  await expect(page.getByText(/collection is unavailable/)).toBeVisible();
  await expect(page.locator("body")).not.toContainText("secret");
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByRole("article")).toHaveCount(1);
  await expect(page.locator(".question")).toHaveCount(1);
});

test("missing source fields stay absent, theme and sidebar work", async ({
  page,
}) => {
  await page.route("**/api/v1/search", (r) =>
    r.fulfill({
      json: {
        ...result,
        results: [{ rank: 1, chunk_text: "Source text", document_id: "D" }],
      },
    }),
  );
  await open(page);
  await ask(page).fill("Look up");
  await send(page).click();
  const card = page.getByRole("article");
  await expect(card).toContainText("[1] D");
  await expect(card).not.toContainText(/RRF|Prakas|Page|undefined|Chunk/);
  await page.getByLabel("Close sidebar").click();
  await page.getByLabel("Open sidebar").click();
  await page.getByText("Settings").click();
  await page.getByRole("checkbox", { name: "Dark mode" }).check();
  await expect(page.locator("html")).toHaveClass("dark");
  await page.keyboard.press("Escape");
});

test("mobile drawer and long text do not overflow", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.route("**/api/v1/search", (r) =>
    r.fulfill({
      json: {
        ...result,
        results: [
          {
            ...mock,
            chunk_text: "long".repeat(1000),
            source_filename: "f".repeat(200),
          },
        ],
      },
    }),
  );
  await open(page);
  await page.getByLabel("Open menu").click();
  await page.getByRole("button", { name: "New chat" }).click();
  await ask(page).fill("reserve");
  await send(page).click();
  await page.getByText("Show full passage").click();
  expect(
    await page
      .locator(".scroll")
      .evaluate((el) => el.scrollWidth <= el.clientWidth),
  ).toBe(true);
  await expect(send(page)).toBeInViewport();
});

test("optional real sample API integration", async ({ page }) => {
  test.skip(
    !process.env.TEST_SAMPLE_API,
    "Launch a sample API and set TEST_SAMPLE_API=1",
  );
  await page.goto("/");
  await expect(
    page.getByText("Sample collection", { exact: false }).first(),
  ).toBeVisible();
  await page.getByRole("button", { name: /loan classification/ }).click();
  await send(page).click();
  await expect(page.getByRole("article").first()).toContainText(
    "repayment capacity",
  );
  await expect(
    page.getByRole("link", { name: /43\.pdf/ }).first(),
  ).toHaveAttribute("href", /43\.pdf#page=3$/);
});
