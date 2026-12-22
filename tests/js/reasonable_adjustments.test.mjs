import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const { composeAdjustmentEmail } = require("../../static/js/reasonable_adjustments.js");

const SAMPLE_CATALOG = [
  {
    id: "extra_time",
    title: "Extra Time on Assessments & Tests",
    email_phrase: "extended time on timed assessments",
  },
  {
    id: "screen_reader",
    title: "Screen-Reader & Keyboard-Compatible Assessments",
    email_phrase: "screen-reader and keyboard-only compatibility",
  },
];

test("composeAdjustmentEmail generates diagnosis-free draft for selected needs", () => {
  const result = composeAdjustmentEmail(SAMPLE_CATALOG, {
    selectedIds: ["extra_time", "screen_reader"],
    recipientName: "Hiring Team",
    companyName: "Northwind",
    roleTitle: "SWE Intern",
    studentName: "Rohan",
  });

  assert.equal(result.disclosureRequired, false);
  assert.deepEqual(result.selectedIds, ["extra_time", "screen_reader"]);
  assert.match(result.subject, /SWE Intern - Northwind/);
  assert.match(result.body, /Dear Hiring Team,/);
  assert.match(result.body, /extended time on timed assessments/);
  assert.match(result.body, /screen-reader and keyboard-only compatibility/);
  assert.match(result.body, /Rohan/);
});

test("composeAdjustmentEmail handles empty selection without error", () => {
  const result = composeAdjustmentEmail(SAMPLE_CATALOG, { selectedIds: [] });
  assert.deepEqual(result.selectedIds, []);
  assert.match(result.subject, /Interview Process/);
  assert.match(result.body, /practical format or access adjustment/);
});
