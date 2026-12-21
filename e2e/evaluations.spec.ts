import { readFile } from "node:fs/promises";
import { test, expect } from "@playwright/test";

if (process.env.LAB_TEST_EVALUATION_ISOLATED !== "1") {
  throw new Error(
    "Use make browser-test. Evaluation reviews require its disposable SQLite store.",
  );
}

const baseline = "20261010T035458Z-37eead9b80a8";
const workbench = `/evaluations?run=${baseline}&case=case-prep-01`;

test("recorded results expose source evidence and a same-case prompt comparison", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(workbench);
  await expect(
    page.getByRole("heading", { name: "Evaluation workbench" }),
  ).toBeVisible();
  await expect(page.getByText("Recorded", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Source snapshot", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Baseline output", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Compare prompts", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Prompt comparison" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Baseline", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Grounded", exact: true }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("human assessment persists through refresh and appears separately in governance", async ({
  page,
  request,
}) => {
  await page.goto(workbench);
  await page
    .getByRole("combobox", { name: "Usefulness", exact: true })
    .selectOption("needs_edit");
  await page
    .getByRole("combobox", { name: "Support for summary claims", exact: true })
    .selectOption("supported");
  await page
    .getByRole("combobox", {
      name: "Concise enough for the task?",
      exact: true,
    })
    .selectOption("false");
  await page
    .getByLabel("Review notes")
    .fill("Isolated browser test: remove repeated quotations.");
  await page
    .getByRole("button", { name: "Start review timer", exact: true })
    .click();
  await page.getByRole("button", { name: "Pause timer", exact: true }).click();
  await page
    .getByRole("button", { name: "Save assessment", exact: true })
    .click();
  await expect(page.getByRole("status")).toContainText("Assessment saved.");
  await page.reload();
  await expect(
    page.getByRole("combobox", { name: "Usefulness", exact: true }),
  ).toHaveValue("needs_edit");
  await expect(page.getByLabel("Review notes")).toHaveValue(
    "Isolated browser test: remove repeated quotations.",
  );
  const detail = await (
    await request.get(`/api/evaluations/runs/${baseline}/cases/case-prep-01`)
  ).json();
  expect(detail.review.timing_method).toBe("browser_stopwatch_unverified");
  expect(detail.review.review_seconds).toBeGreaterThanOrEqual(0);
  expect(detail.result.summary_factual_accuracy).toBe("unassessed");
  await page.goto("/governance");
  await expect(
    page.getByRole("heading", { name: "Governance & review" }),
  ).toBeVisible();
  await expect(
    page.getByRole("cell", {
      name: "Isolated browser test: remove repeated quotations.",
    }),
  ).toBeVisible();
});

test("recorded mode bounds the dataset picker and cannot start inference", async ({
  page,
  request,
}) => {
  await page.goto("/runs");
  await expect(
    page.getByText("Live runs disabled", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("combobox", { name: "Dataset", exact: true })
    .selectOption("case-prep-holdout-v1");
  const count = page.getByLabel(/Number of requests/);
  await expect(count).toHaveAttribute("max", "12");
  await count.fill("12");
  await page.getByRole("checkbox").check();
  await expect(
    page.getByRole("button", { name: "Start 12 requests", exact: true }),
  ).toBeDisabled();
  const response = await request.post("/api/evaluations/jobs", {
    headers: { Origin: new URL(process.env.LAB_TEST_UI_URL!).origin },
    data: {
      request_id: "00000000-0000-4000-8000-000000000001",
      dataset_version: "case-prep-v1",
      variant: "baseline",
      limit: 1,
      max_output_tokens: 4096,
      acknowledge_cost: true,
    },
  });
  expect(response.status()).toBe(409);
  expect(
    (await (await request.get("/api/evaluations/config")).json()).active_job,
  ).toBeNull();
});

test("evaluation service errors recover with an explicit retry", async ({
  page,
}) => {
  let failing = true;
  await page.route("**/api/evaluations/runs", async (route) => {
    if (failing)
      await route.fulfill({
        status: 503,
        json: { detail: "Isolated evaluation service unavailable." },
      });
    else await route.continue();
  });
  await page.goto("/evaluations");
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Isolated evaluation service unavailable.",
  );
  failing = false;
  await page.getByRole("button", { name: "Try again", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Source snapshot", exact: true }),
  ).toBeVisible();
});

test("evaluation mobile layout remains usable and exports the unchanged report", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto(workbench);
  await expect(
    page.getByLabel("Search scenarios", { exact: true }),
  ).toBeVisible();
  await page.getByLabel("Search scenarios", { exact: true }).focus();
  await expect(
    page.getByLabel("Search scenarios", { exact: true }),
  ).toBeFocused();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  const downloadReady = page.waitForEvent("download");
  await page
    .getByRole("button", { name: "Export run JSON", exact: true })
    .click();
  const download = await downloadReady;
  const path = await download.path();
  expect(download.suggestedFilename()).toBe(`${baseline}.json`);
  expect(path).toBeTruthy();
  const report = JSON.parse(await readFile(path!, "utf8"));
  expect(report.results).toHaveLength(24);
  expect(report.results[0].summary_factual_accuracy).toBe("unassessed");
  expect(report.estimated_cost_usd).toBeNull();
  expect(report.reviews).toBeUndefined();
  await page.screenshot({
    path: "output/playwright/evaluation-mobile.png",
    fullPage: true,
  });
});

test("evaluation proxy rejects unrelated routes, cross-origin writes, and oversized bodies", async ({
  request,
}) => {
  const path = `/api/evaluations/runs/${baseline}/cases/case-prep-01/review`;
  expect(
    (await request.get("/api/evaluations/arbitrary-command")).status(),
  ).toBe(404);
  expect(
    (
      await request.put(path, {
        headers: { Origin: "https://unrelated.invalid" },
        data: {},
      })
    ).status(),
  ).toBe(403);
  expect((await request.put(path, { data: {} })).status()).toBe(403);
  expect(
    (
      await request.put(path, {
        headers: { Origin: new URL(process.env.LAB_TEST_UI_URL!).origin },
        data: { note: "x".repeat(20000) },
      })
    ).status(),
  ).toBe(413);
});
