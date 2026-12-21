import assert from "node:assert/strict";
import { chromium } from "@playwright/test";
import { readFile } from "node:fs/promises";
const url = process.argv[2] || "http://127.0.0.1:3000/pharma";
const browser = await chromium.launch({
  channel: process.env.LAB_BROWSER_CHANNEL || undefined,
});
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
    reducedMotion: "reduce",
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(6000);
  await page.goto(url, { waitUntil: "domcontentloaded" });
  const btn = (name) => page.getByRole("button", { name });
  const tab = (t) => page.locator('.ph-tabs a[href="#' + t + '"]').click();
  await btn(/Listen to the tour/).click();
  const audio = page.locator(".ph-player audio");
  await page.waitForFunction(
    () => document.querySelector(".ph-player audio")?.currentTime > 0,
  );
  await audio.evaluate((a) => a.pause());
  for (const [time, text] of [
    [5, "Request the signature page"],
    [10, "Withdraw the draft"],
    [19, "Request a signed office note"],
    [22, "Block outreach"],
    [26, "Benchmarks"],
    [35, "Release review"],
    [46, "Business value"],
    [52, "Monitoring"],
  ]) {
    await audio.evaluate((a, t) => {
      a.currentTime = t;
    }, time);
    await page
      .locator(".ph-scene:visible, .ph-heading")
      .getByText(text, { exact: true })
      .first()
      .waitFor({ state: "visible" });
  }
  await btn("Exit tour").click();
  for (const name of ["replay", "compare", "release", "value", "monitor"]) {
    await tab(name);
    await btn("Walkthrough").click();
    await page.locator("dialog.walkthrough-dialog[open] h2").waitFor();
    await page.keyboard.press("Escape");
    await page
      .locator("dialog.walkthrough-dialog[open]")
      .waitFor({ state: "detached" });
  }
  await tab("compare");
  await btn(/Use in release/).click();
  await page.locator(".rl mark").waitFor();
  assert.equal(await btn("Approve pilot").isEnabled(), false);
  await page.getByLabel("Reviewer", { exact: true }).fill("QA");
  await page
    .getByLabel("Rationale", { exact: true })
    .fill("Remove copied directions.");
  await btn("Record hold").click();
  await page.getByLabel("Owner", { exact: true }).fill("Workflow team");
  await btn("Create issue").click();
  await btn(/Apply structured display/).click();
  assert.equal(await page.locator(".rl mark").count(), 0);
  await page.getByLabel(/I verified/).check();
  await btn("Close issue").click();
  await page.getByLabel("Reviewer", { exact: true }).fill("QA");
  await page
    .getByLabel("Rationale", { exact: true })
    .fill("Verified the structured display.");
  await btn("Approve pilot").click();
  await page.reload();
  await page.locator(".rl-title h2").getByText("Pilot approved").waitFor();
  const saved = page.waitForEvent("download");
  await btn(/Export decision/).click();
  const receipt = JSON.parse(
    await readFile(await (await saved).path(), "utf8"),
  );
  assert.deepEqual(
    receipt.log.map((e) => e.what),
    [
      "Pilot approved",
      "Issue verified",
      "Checks received",
      "Issue assigned",
      "Hold recorded",
      "Checks received",
    ],
  );
  await tab("replay");
  await btn(/v1 · Snapshot/).click();
  await btn(/Run 24/).click();
  await btn(/Review release/).click();
  await page.locator(".rl-title h2").getByText("Blocked").waitFor();
  await tab("monitor");
  await btn("Introduce regression").click();
  await btn("Send to release review").click();
  await page.getByText("1 / 4", { exact: true }).waitFor();
  await tab("monitor");
  await btn(/Roll back to/).click();
  await btn("Send to release review").click();
  await page.getByText("4 / 4", { exact: true }).waitFor();
  for (const w of [320, 375, 768, 1440]) {
    await page.setViewportSize({ width: w, height: 920 });
    for (const t of ["replay", "compare", "release", "value", "monitor"]) {
      await tab(t);
      await page.waitForFunction(
        (t) =>
          document
            .querySelector(".ph-tabs [aria-current]")
            ?.getAttribute("href") ===
          "#" + t,
        t,
      );
      assert.ok(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
        t + " overflow at " + w,
      );
    }
  }
  assert.deepEqual(errors, []);
  console.log(
    "Verified tour scenes, five walkthroughs, release hold, remediation, export and persistence, replay + monitor handoffs, rollback, and four screen widths.",
    url,
  );
} finally {
  await browser.close();
}
