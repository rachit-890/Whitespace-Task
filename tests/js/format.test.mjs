// Unit tests for the pure helpers in app/static/js/format.js. Run: node --test tests/js
import test from "node:test";
import assert from "node:assert/strict";
import {
  MINUS, flagLabel, signed, mean2, gasArithmetic, percent, daysLabel, plural, sortRows, levelsBestFirst, roleLabel,
} from "../../app/static/js/format.js";

test("signed uses a real minus sign and n/a for missing", () => {
  assert.equal(signed(2), "+2");
  assert.equal(signed(0), "0");
  assert.equal(signed(-1), `${MINUS}1`);
  assert.equal(signed(null), "n/a");
  assert.equal(signed(undefined), "n/a");
});

test("mean2 rounds to two places and handles missing and negative", () => {
  assert.equal(mean2(5 / 3), "1.67");
  assert.equal(mean2(0), "0.00");
  assert.equal(mean2(null), "n/a");
  assert.equal(mean2(-0.5), `${MINUS}0.50`);
});

test("gasArithmetic shows the sum of latest ratings over the goals that have one", () => {
  const goals = [{ latest: 2 }, { latest: 0 }, { latest: 3 - 2 }, { latest: null }];
  assert.equal(gasArithmetic(goals), "(2 + 0 + 1) \u00f7 3 = 1.00");
  assert.equal(gasArithmetic([{ latest: -1 }, { latest: 0 }]), `(${MINUS}1 + 0) \u00f7 2 = ${MINUS}0.50`);
  assert.match(gasArithmetic([{ latest: null }]), /No goal has a valid rating/);
  assert.match(gasArithmetic([]), /No goal has a valid rating/);
});

test("percent, daysLabel, plural", () => {
  assert.equal(percent(30, 35), "86%");
  assert.equal(percent(0, 0), "n/a");
  assert.equal(daysLabel(null), "No session");
  assert.equal(daysLabel(0), "today");
  assert.equal(daysLabel(1), "1 day ago");
  assert.equal(daysLabel(40), "40 days ago");
  assert.equal(plural(1, "goal"), "1 goal");
  assert.equal(plural(2, "goal"), "2 goals");
  assert.equal(plural(6, "active coachee"), "6 active coachees");
  assert.equal(plural(0, "problem"), "0 problems");
});

test("sortRows sorts numbers numerically, text naturally, and keeps nulls last both ways", () => {
  const rows = [{ v: 10 }, { v: null }, { v: 2 }, { v: -1 }];
  assert.deepEqual(sortRows(rows, "v", "asc").map((r) => r.v), [-1, 2, 10, null]);
  assert.deepEqual(sortRows(rows, "v", "desc").map((r) => r.v), [10, 2, -1, null]);
  const names = [{ n: "Coachee 10" }, { n: "Coachee 9" }, { n: "Coachee 08" }];
  assert.deepEqual(sortRows(names, "n", "asc").map((r) => r.n), ["Coachee 08", "Coachee 9", "Coachee 10"]);
  assert.deepEqual(sortRows(rows, "v", "asc", (r) => r.v * 2).length, 4); // custom picker, input untouched
  assert.deepEqual(rows.map((r) => r.v), [10, null, 2, -1]); // not mutated
});

test("levelsBestFirst puts +2 on top", () => {
  const levels = [-2, -1, 0, 1, 2].map((rating) => ({ rating, text: String(rating) }));
  assert.deepEqual(levelsBestFirst(levels).map((l) => l.rating), [2, 1, 0, -1, -2]);
});

test("flag and role labels", () => {
  assert.equal(flagLabel("NO_SESSION_28D"), "No session in 28 days");
  assert.equal(flagLabel("ESCALATION"), "Refer under the wellbeing protocol");
  assert.equal(flagLabel("SOMETHING_NEW"), "SOMETHING_NEW"); // unknown codes show as they are
  assert.equal(roleLabel("partner"), "White Spaces partner");
});
