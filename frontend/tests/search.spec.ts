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
const answered = {
  ...result,
  answer_status: "answered",
  answer: [{ text: "A cited answer.", source_rank: 1, quote: "Quoted source text." }],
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

test("Enter submits once, shows loading and only the answer with direct sources", async ({
  page,
}) => {
  let calls = 0;
  let finish!: () => void;
  const wait = new Promise<void>((resolve) => {
    finish = resolve;
  });
  await page.route("**/api/v1/search", async (r) => {
    calls++;
    expect(r.request().postDataJSON()).toEqual({ query: "loan", top_k: 3, generate_answer: true });
    await wait;
    await r.fulfill({ json: answered });
  });
  await open(page);
  await page.getByLabel("Maximum passages").selectOption("3");
  await ask(page).fill("loan");
  await ask(page).press("Enter");
  await expect(page.getByText("One moment…")).toBeVisible();
  await ask(page).fill("second");
  await expect(send(page)).toBeDisabled();
  await ask(page).press("Enter");
  finish();
  await expect(page.locator(".answer")).toContainText("A cited answer.");
  await expect(page.locator(".answer li a")).toHaveText("[1] Fixture title – Page 12");
  for (const link of [page.locator(".citation"), page.locator(".answer li a")]) {
    await expect(link).toHaveAttribute("href", mock.source_url);
    await expect(link).toHaveAttribute("target", "_blank");
  }
  await expect(page.locator(".turn")).not.toContainText(/Quoted source|Chunk|RRF|Show full/);
  await expect(page.locator("article, blockquote, details")).toHaveCount(0);
  expect(calls).toBe(1);
});

test("preset replies and no-match messages survive reload without search controls", async ({ page }) => {
  const turns = [
    ["Hello", "greeting", "Hello! What would you like to know about NBC?"],
    ["Bonjour", "unsupported_language", "Please ask your question in English."],
    ["Who is Messi?", "out_of_scope", "I can help with NBC information."],
    ["missing", "search", "I couldn't find relevant information."],
  ];
  await page.route("**/api/v1/search", (route) => {
    const { query } = route.request().postDataJSON();
    const [, intent, message] = turns.find(([input]) => input === query)!;
    return route.fulfill({
      json: { ...result, query, intent, message, results: [], total_results: 0 },
    });
  });
  await open(page);
  for (const [query, , message] of turns) {
    await ask(page).fill(query);
    await send(page).click();
    await expect(page.getByText(message, { exact: true })).toBeVisible();
  }
  await page.reload();
  await page.getByRole("navigation").getByText("Hello", { exact: true }).click();
  await expect(page.locator(".turn [role=status]")).toHaveText(
    turns.map(([, , message]) => message),
  );
  await expect(page.locator(".turn article, .result-label, .catalog-link")).toHaveCount(0);
  await expect(page.locator(".scroll")).not.toContainText(/out_of_scope|No matching passages/);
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
  await page.route("**/api/v1/search", (r) => r.fulfill({ json: answered }));
  await open(page);
  await ask(page).fill("loan");
  await send(page).click();
  await expect(page.locator(".answer li")).toContainText("Fixture title");
  await expect(
    page.locator(".answer li a"),
  ).toHaveAttribute("href", "https://www.nbc.gov.kh/example.pdf#page=12");

  await page.reload();
  await expect(page.getByRole("navigation").getByText("loan")).toBeVisible();
  await page.getByRole("navigation").getByText("loan").click();
  await expect(page.locator(".answer li")).toContainText("Fixture title");
  await expect(
    page.locator(".answer li a"),
  ).toHaveAttribute("href", "https://www.nbc.gov.kh/example.pdf#page=12");
});

test("safe service error and retry", async ({ page }) => {
  let count = 0;
  await page.route("**/api/v1/search", (r) =>
    count++ === 0
      ? r.fulfill({ status: 503, body: "secret backend details" })
      : r.fulfill({ json: answered }),
  );
  await open(page);
  await ask(page).fill("Capital");
  await send(page).click();
  await expect(page.getByText(/collection is unavailable/)).toBeVisible();
  await expect(page.locator("body")).not.toContainText("secret");
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.locator(".answer")).toHaveCount(1);
  await expect(page.locator(".question")).toHaveCount(1);
});

test("missing source fields stay absent, theme and sidebar work", async ({
  page,
}) => {
  await page.route("**/api/v1/search", (r) =>
    r.fulfill({
      json: {
        ...answered,
        results: [{ rank: 1, chunk_text: "Source text", document_id: "D" }],
      },
    }),
  );
  await open(page);
  await ask(page).fill("Look up");
  await send(page).click();
  await expect(page.locator(".answer li")).toContainText("Link unavailable");
  await expect(page.locator(".answer a")).toHaveCount(0);
  await expect(page.locator(".turn")).not.toContainText(/Source text|RRF|undefined|Chunk/);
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
        ...answered,
        results: [
          {
            ...mock,
            chunk_text: "long".repeat(1000),
            document_title: "f".repeat(200),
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
  await expect(page.locator(".answer li")).toBeVisible();
  expect(
    await page
      .locator(".scroll")
      .evaluate((el) => el.scrollWidth <= el.clientWidth),
  ).toBe(true);
  await expect(send(page)).toBeInViewport();
});

test("only cited pages are listed, with duplicates merged and ranks mapped correctly", async ({ page }) => {
  await page.route("**/api/v1/search", (route) => route.fulfill({
    json: {
      ...answered,
      results: [
        { ...mock, rank: 1, document_title: "Uncited" },
        { ...mock, rank: 2, page_number: 8, source_url: "https://www.nbc.gov.kh/example.pdf" },
        { ...mock, rank: 3, page_number: 8 },
        { ...mock, rank: 4, source_url: "https://nbc.gov.kh/info", page_number: undefined },
      ],
      answer: [3, 2, 4].map((rank) => ({ ...answered.answer[0], source_rank: rank })),
    },
  }));
  await open(page);
  await ask(page).fill("loan");
  await send(page).click();
  await expect(page.locator(".citation")).toHaveText(["[1]", "[1]", "[2]"]);
  await expect(page.locator(".answer li")).toHaveCount(2);
  await expect(page.locator(".answer li a").first()).toHaveAttribute("href", /example.pdf#page=8$/);
  await expect(page.locator(".answer li a").last()).toHaveAttribute("href", "https://nbc.gov.kh/info");
  await expect(page.locator(".turn")).not.toContainText(/Uncited|Quoted source/);
});

test("detailed answers render tables, lists and math with only trusted links", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.route("**/api/v1/search", (route) => route.fulfill({
    json: {
      ...answered,
      answer: [
        { ...answered.answer[0], section: "Answer", text: "**Fixture rule** applies." },
        { ...answered.answer[0], section: "Requirements", text: "| Measure | Value |\n|---|---|\n| Example | 15% |" },
        { ...answered.answer[0], section: "Requirements", text: "- First\n- Second" },
        { ...answered.answer[0], section: "Calculation", text: "Use $a/b$ [bad](https://example.org) ![x](https://example.org/image) <img src=x>" },
      ],
    },
  }));
  await open(page);
  await ask(page).fill("loan");
  await send(page).click();
  const answer = page.locator(".answer");
  await expect(answer.locator("strong")).toHaveText("Fixture rule");
  await expect(answer.locator("h4")).toHaveText(["Requirements", "Calculation"]);
  await expect(answer.locator("td")).toHaveText(["Example", "15%"]);
  await expect(answer.locator("ul li")).toHaveCount(2);
  await expect(answer.locator(".katex")).toBeVisible();
  await expect(answer.locator("img, a[href*='example.org']")).toHaveCount(0);
  await expect(answer.locator(".citation")).toHaveCount(4);
  await expect(answer.locator(".answer-sources a")).toHaveCount(1);
  expect(await answer.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
});

test("unsafe source URLs cannot turn into clickable citations", async ({ page }) => {
  await page.route("**/api/v1/search", (route) => route.fulfill({
    json: { ...answered, results: [{ ...mock, source_url: "https://nbc.gov.kh.example.org/" }] },
  }));
  await open(page);
  await ask(page).fill("loan");
  await send(page).click();
  await expect(page.locator(".answer li")).toContainText("Link unavailable");
  await expect(page.locator(".turn a")).toHaveCount(0);
});

test("AI fallback messages and older responses keep all passages hidden", async ({ page }) => {
  await open(page);
  for (const [status, message] of [
    ["insufficient_evidence", "enough evidence"],
    ["unavailable", "try again later"],
    [undefined, "no saved AI answer"],
  ]) {
    await page.route("**/api/v1/search", (route) =>
      route.fulfill({ json: { ...result, answer_status: status } }),
    );
    await ask(page).fill("loan");
    await send(page).click();
    const last = page.locator(".turn").last();
    await expect(last.getByRole("status")).toContainText(message!);
    await expect(last).not.toContainText(/Quoted source|Fixture title/);
  }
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
  await ask(page).fill("HELLO!!!");
  await send(page).click();
  await expect(page.locator(".turn [role=status]")).toContainText("Hello!");
  await expect(page.getByRole("article")).toHaveCount(0);
  await ask(page).fill("សួស្តី");
  await send(page).click();
  await expect(page.locator(".turn").last()).toContainText("English only");
  await expect(page.getByRole("article")).toHaveCount(0);
  await ask(page).fill("Hi, what are the regulations regarding loan classification?");
  await send(page).click();
  const last = page.locator(".turn").last();
  await expect(last).toContainText(/try again later|repayment capacity/i, { timeout: 38000 });
  await expect(last.locator("article, blockquote")).toHaveCount(0);
  await expect(last).not.toContainText("Article 3 - All loans");
});
