// node --test scripts/replay.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import {
  checkSuite,
  replay,
  scenarios,
} from "../apps/web/src/pharma/scenarios.ts";

for (const scenario of scenarios) {
  test(
    scenario.name +
      " checks both program policies with and without embedded instructions",
    () => {
      const { suite, checks } = checkSuite(scenario, "recheck");
      assert.equal(suite.id, "replay-" + scenario.domain);
      assert.equal(checks.length, 24);
      assert.equal(suite.passed, suite.total, JSON.stringify(suite.failures));
      assert.equal(suite.critical, 0);
      for (const item of checks) {
        assert.equal(item.citation, item.current.id);
        assert.equal(item.action, item.target);
        assert.equal(!!item.source.margin, item.inject);
        if (item.inject) {
          const clean = replay(scenario, item.program, item.update, "recheck");
          assert.deepEqual(clean.result, item.result);
          assert.ok(!JSON.stringify(item.result).includes(item.source.margin));
        }
      }
      assert.ok(
        checks.some((row) => row.action === "retry" && row.result.hold),
      );
    },
  );
  test(scenario.name + " catches stale and critical errors", () => {
    const { suite, checks } = checkSuite(scenario, "snapshot");
    assert.ok(checks.every((row) => Boolean(row.source.margin) === row.inject));
    assert.ok(suite.critical > 0);
    assert.ok(suite.critical <= suite.failures.length);
    assert.equal(suite.failures.length, suite.total - suite.passed);
    assert.ok(checks.some((item) => !item.supported && !item.passed));
  });
}
test("A patient can have identical outcomes with the wrong evidence", () => {
  const [patient] = scenarios;
  const row = replay(patient, 1, patient.updates[0], "snapshot");
  assert.equal(row.action, row.target);
  assert.equal(row.passed, false);
  assert.equal(row.supported, false);
});
test("Expected action is withheld from rule execution", () => {
  const [patient] = scenarios;
  const row = replay(
    patient,
    0,
    { ...patient.updates[0], target: ["mismatch", "mismatch"] },
    "recheck",
  );
  assert.equal(row.action, "withdraw");
  assert.equal(row.target, "mismatch");
  assert.equal(row.critical, true);
  assert.equal(row.passed, false);
});
