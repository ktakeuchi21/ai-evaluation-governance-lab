import { defineConfig } from "@playwright/test";

if (
  !process.env.LAB_TEST_UI_URL ||
  !/^lab_test_[0-9a-f]{32}$/.test(process.env.LAB_TEST_DATABASE_NAME || "")
) {
  throw new Error(
    "Use make browser-test. Browser writes require the runner's disposable lab_test database.",
  );
}

export default defineConfig({
  testDir: "./e2e",
  timeout: 30000,
  workers: 1,
  retries: 0,
  outputDir: "output/playwright/results",
  reporter: "list",
  use: {
    baseURL: process.env.LAB_TEST_UI_URL,
    browserName: "chromium",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
});
