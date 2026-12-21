import { strict as assert } from "node:assert";
import test from "node:test";
import {
  defaults,
  forecast,
  timeline,
  monitorChecks,
  weeklyVolume,
  metricKeys,
} from "../apps/web/src/pharma/economics.ts";

test("The illustrated rollout counts staff, patient and office time separately", () => {
  const f = forecast(defaults);
  assert.equal(f.annual, 36000);
  assert.equal(f.staff, 2640);
  assert.equal(f.patients, -240);
  assert.equal(f.offices, 480);
  assert.equal(f.totalHours, 2880);
  assert.equal(f.net, 41520);
  assert.equal(f.payback, 8);
  assert.equal(f.days, 3.4);
  const burden = forecast({ ...defaults, patientAfter: 100, officeAfter: 100 });
  assert.ok(burden.totalHours < 0);
  assert.equal(burden.net, f.net);
});

test("No adoption leaves fixed costs, no handling benefit and no payback", () => {
  const f = forecast({ ...defaults, adoption: 0 });
  assert.equal(f.staff, 0);
  assert.equal(f.days, defaults.daysManual);
  assert.equal(f.net, -78000);
  assert.equal(f.roi, -100);
  assert.equal(f.payback, null);
  assert.equal(forecast({ ...defaults, volume: 0 }).days, null);
});

test("Negative capacity, zero spend and immediate payback are distinct", () => {
  assert.ok(forecast({ ...defaults, review: defaults.manual }).staff < 0);
  const noCost = forecast({ ...defaults, inference: 0, monthly: 0, launch: 0 });
  assert.equal(noCost.roi, null);
  assert.equal(noCost.payback, 0);
  assert.equal(noCost.net, noCost.capacity);
});

test("Weekly simulation keeps earlier evidence when the candidate rolls back", () => {
  const prior = timeline("healthy");
  const incident = timeline("incident");
  const rollback = timeline("rollback");
  assert.deepEqual(rollback.slice(0, 8), prior);
  assert.deepEqual(rollback.slice(0, 10), incident);
  for (const row of rollback) {
    for (const key of metricKeys) {
      for (const counts of [row.prior, row.candidate]) {
        assert.ok(
          Number.isInteger(counts[key]) &&
            counts[key] >= 0 &&
            counts[key] <= weeklyVolume,
        );
      }
    }
  }
  const before = monitorChecks(prior.at(-1));
  const during = monitorChecks(incident.at(-1));
  const after = monitorChecks(rollback.at(-1));
  assert.equal(before.passed, 4);
  assert.equal(before.version, "v1.5");
  assert.equal(during.critical, 1);
  assert.equal(during.passed, 1);
  assert.equal(during.failures.length, 3);
  assert.equal(after.version, "v1.4");
  assert.equal(after.passed, 4);
  assert.equal(after.critical, 0);
  assert.equal(rollback.at(-1).candidate.identity, 1);
});

test("Threshold equality passes, a single missed escalation blocks", () => {
  const week = timeline("healthy")[0];
  week.deployed.repeats = 25;
  week.deployed.support = 5;
  assert.equal(monitorChecks(week).passed, 4);
  week.deployed.escalation = 1;
  assert.equal(monitorChecks(week).critical, 1);
});
