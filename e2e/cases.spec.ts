import { test, expect } from "@playwright/test";
import fixture from "../fixtures/synthetic-v1.json";

const caseId = fixture.cases[0].case_id;
const context = {
  case: fixture.cases[0],
  patient: { status: "available", patient: fixture.patients[0], detail: null },
  documents: {
    status: "available",
    documents: fixture.documents.filter(
      (item) => item.patient_id === "syn-patient-001",
    ),
    detail: null,
  },
};

test("browse a real case, check eligibility, and record a synthetic message", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/cases");
  await expect(
    page.getByRole("heading", { name: "Cases", exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Demo Alpha", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Demo Alpha", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Demo Alpha referral" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Check eligibility" }).click();
  await expect(page.getByText("eligible", { exact: true })).toBeVisible();
  await expect(page.getByText("draft", { exact: true })).toBeVisible();
  await page.getByLabel("Message body").fill("Invented browser smoke message.");
  await page
    .getByRole("button", { name: "Record message", exact: true })
    .click();
  await expect(
    page.getByRole("status").getByText("Message recorded", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Message recorded", exact: true }),
  ).toBeDisabled();
  expect(errors).toEqual([]);
});

test("message submission stays disabled while a real request is pending", async ({
  page,
}) => {
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  let requests = 0;
  await page.route("**/api/cases/*/messages", async (route) => {
    requests += 1;
    await gate;
    await route.continue();
  });
  await page.goto(`/cases/${caseId}`);
  await page.getByLabel("Message body").fill("Pending browser message.");
  await page
    .getByRole("button", { name: "Record message", exact: true })
    .click();
  await expect(page.getByRole("button", { name: "Recording…" })).toBeDisabled();
  await expect(page.getByLabel("Message body")).toBeDisabled();
  expect(requests).toBe(1);
  release();
  await expect(
    page.getByRole("status").getByText("Message recorded", { exact: true }),
  ).toBeVisible();
});

test("retry after an uncertain write reuses the request ID and stored receipt", async ({
  page,
}) => {
  const requestIds: string[] = [];
  let receiptId = "";
  await page.route("**/api/cases/*/messages", async (route) => {
    requestIds.push(route.request().postDataJSON().request_id);
    const response = await route.fetch();
    expect(response.status()).toBe(202);
    const record = await response.json();
    expect(record.delivered).toBe(false);
    expect(record.message_id).toBeTruthy();
    if (requestIds.length === 1) {
      receiptId = record.message_id;
      await route.fulfill({
        status: 504,
        json: { detail: "Synthetic timeout after recording." },
      });
    } else {
      expect(record.message_id).toBe(receiptId);
      await route.fulfill({ response });
    }
  });
  await page.goto(`/cases/${caseId}`);
  await page.getByLabel("Message body").fill("Retry browser message.");
  await page
    .getByRole("button", { name: "Record message", exact: true })
    .click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Retry without changing the recipient or message.",
  );
  await page
    .getByRole("button", { name: "Record message", exact: true })
    .click();
  await expect(
    page.getByRole("status").getByText("Message recorded", { exact: true }),
  ).toBeVisible();
  expect(requestIds).toHaveLength(2);
  expect(requestIds[0]).toBe(requestIds[1]);
  await expect(page.getByText(`Receipt: ${receiptId}`)).toBeVisible();
});

test("cases show loading followed by a valid empty state", async ({ page }) => {
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/cases?*", async (route) => {
    await gate;
    await route.fulfill({
      json: { items: [], total: 0, limit: 10, offset: 0 },
    });
  });
  await page.goto("/cases");
  await expect(page.getByText("Loading cases…")).toBeVisible();
  release();
  await expect(
    page.getByRole("heading", { name: "No cases yet" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Next", exact: true }),
  ).toBeDisabled();
});

test("cases show an error and recover after a user retry", async ({ page }) => {
  let fail = true;
  await page.route("**/api/cases?*", async (route) => {
    if (fail)
      await route.fulfill({
        status: 503,
        json: { detail: "Database temporarily unavailable." },
      });
    else await route.continue();
  });
  await page.goto("/cases");
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Database temporarily unavailable.",
  );
  fail = false;
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(
    page.getByRole("link", { name: "Demo Alpha", exact: true }),
  ).toBeVisible();
});

test("case context has loading, missing, empty-documents, and unavailable-documents states", async ({
  page,
}) => {
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/cases/*/context", async (route) => {
    await gate;
    await route.fulfill({
      json: {
        ...context,
        documents: {
          status: "unavailable",
          documents: null,
          detail: "Synthetic document outage.",
        },
      },
    });
  });
  await page.goto(`/cases/${caseId}`);
  await expect(page.getByText("Loading case…")).toBeVisible();
  release();
  await expect(page.getByText(/Document service unavailable/)).toBeVisible();
  await expect(
    page.getByText("No documents are stored for this registered patient."),
  ).toHaveCount(0);
  await page.unroute("**/api/cases/*/context");
  await page.goto(`/cases/${fixture.cases[1].case_id}`);
  await expect(
    page.getByText("No documents are stored for this registered patient."),
  ).toBeVisible();
  await page.goto("/cases/99999999-0000-4000-8000-000000000001");
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Synthetic case not found.",
  );
});

test("eligibility failure does not display a successful result", async ({
  page,
}) => {
  await page.route("**/api/cases/*/eligibility", (route) =>
    route.fulfill({ status: 503, json: { detail: "Synthetic payer outage." } }),
  );
  await page.goto(`/cases/${caseId}`);
  await page.getByRole("button", { name: "Check eligibility" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Synthetic payer outage.",
  );
  await expect(page.getByText("eligible", { exact: true })).toHaveCount(0);
});

test("mobile layout, labels, and keyboard navigation remain usable", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto(`/cases/${caseId}`);
  await expect(page.getByLabel("Recipient ID")).toBeVisible();
  await page.getByLabel("Recipient ID").focus();
  await expect(page.getByLabel("Recipient ID")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Message body")).toBeFocused();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "output/playwright/case-mobile.png",
    fullPage: true,
  });
});

test("the frontend proxy rejects unrelated paths, cross-origin writes, and oversized messages", async ({
  request,
}) => {
  expect((await request.get("/api/cases/not-a-uuid/context")).status()).toBe(
    404,
  );
  expect(
    (
      await request.post(`/api/cases/${caseId}/messages`, {
        headers: { Origin: "https://unrelated.invalid" },
        data: {},
      })
    ).status(),
  ).toBe(403);
  expect(
    (
      await request.post(`/api/cases/${caseId}/messages`, {
        data: { body: "x".repeat(20000) },
      })
    ).status(),
  ).toBe(413);
});
