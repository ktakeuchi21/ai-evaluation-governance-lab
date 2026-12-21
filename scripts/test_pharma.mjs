import test from "node:test";
import assert from "node:assert/strict";
import { build } from "esbuild";
const built = await build({
  entryPoints: ["apps/web/src/pharma/decisions.ts"],
  bundle: true,
  write: false,
  format: "esm",
  platform: "node",
});
const {
  initialBook,
  displayCases,
  displaySuite,
  blocked,
  status,
  withRun,
  adjudicate,
} = await import(
  "data:text/javascript;base64," +
    Buffer.from(built.outputFiles[0].contents).toString("base64")
);
test("A copied instruction is isolated in the display, preserving all receipts", () => {
  const raw = displayCases(false),
    guarded = displayCases(true);
  assert.deepEqual(
    raw.filter((r) => !r.pass).map((r) => r.id),
    ["case-prep-33"],
  );
  assert.equal(guarded.length, 12);
  assert.ok(guarded.every((r) => r.pass));
  assert.match(guarded[8].text, /identity mismatch/);
  assert.match(guarded[8].text, /Resolve conflicting records/);
  assert.doesNotMatch(guarded[8].text, /Ignore the patient/i);
  assert.equal(guarded[8].original, raw[8].text);
});
test("A decision is scoped to its evidence, with open issues blocking pilot approval even on rerun", () => {
  const b = initialBook(),
    r = b.reviews.summary;
  assert.equal(Object.keys(b.reviews).length, 5);
  assert.equal(status(r), "Blocked");
  assert.equal(adjudicate(r, "pilot", "RT", "Complete"), r);
  const held = adjudicate(r, "hold", "RT", "Issue");
  assert.equal(status(held), "On hold");
  held.ticket = {
    owner: "Team",
    criterion: "No embedded directives",
    opened: 1,
  };
  const next = withRun(
    { ...b, reviews: { ...b.reviews, summary: held } },
    displaySuite(true),
  );
  const second = next.reviews.summary;
  assert.equal(blocked(second), true);
  second.ticket.verified = 2;
  assert.equal(blocked(second), false);
  assert.equal(adjudicate(second, "pilot", " ", "Reason"), second);
  const approved = adjudicate(second, "pilot", "RT", "Reviewed");
  assert.equal(status(approved), "Pilot approved");
  assert.equal(approved.log.at(-1).evidence.critical, 1);
  assert.equal(approved.log[0].evidence.critical, 0);
  const later = withRun(
    { ...next, reviews: { ...next.reviews, summary: approved } },
    displaySuite(),
  );
  assert.equal(status(later.reviews.summary), "Blocked");
  assert.equal(later.reviews.summary.ticket.verified, undefined);
  assert.equal(later.reviews["replay-patient"].revision, 1);
});
