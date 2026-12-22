import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const {
  filterDirectoryEntries,
  windowKeyToDays,
  safeHttpUrl,
} = require("../../static/js/funding_mentorship.js");

const SAMPLE_ENTRIES = [
  {
    id: "prog-01",
    name: "Google Generation Scholarship",
    provider: "Google",
    eligibility: "2nd year CS women students",
    benefits: "Tuition funding",
    eligible_years: ["2nd Year", "3rd Year"],
    gender_focus: "women_non_binary",
    branches: ["CS/IT"],
    days_remaining: 20,
    is_expired: false,
    is_bookmarked: true,
  },
  {
    id: "prog-28",
    name: "Old Expired Cohort",
    provider: "Acme",
    eligibility: "1st year",
    benefits: "Mentorship",
    eligible_years: ["1st Year"],
    gender_focus: "all",
    branches: ["All Branches"],
    days_remaining: -10,
    is_expired: true,
    is_bookmarked: false,
  },
];

test("filterDirectoryEntries hides expired by default and combines filters", () => {
  assert.equal(filterDirectoryEntries(SAMPLE_ENTRIES, {}).length, 1);
  assert.equal(filterDirectoryEntries(SAMPLE_ENTRIES, { includeExpired: true }).length, 2);

  const combined = filterDirectoryEntries(SAMPLE_ENTRIES, {
    year: "2nd Year",
    genderFocus: "women_non_binary",
    branch: "CS/IT",
    maxDays: windowKeyToDays("within_30_days"),
    bookmarkedOnly: true,
  });
  assert.equal(combined.length, 1);
  assert.equal(combined[0].id, "prog-01");
  assert.equal(safeHttpUrl("javascript:alert(1)"), "#");
});
