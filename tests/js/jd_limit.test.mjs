import assert from "node:assert/strict";
import test from "node:test";

import {
  JD_MAX_CHARS,
  analyzeJdLength,
  trimJdHead,
  trimJdHeadAndTail,
} from "../../static/js/modules/jd_limit.js";

test("analyzeJdLength distinguishes under, equal, and over limit cleanly", () => {
  const under = analyzeJdLength("a".repeat(100), JD_MAX_CHARS);
  assert.equal(under.isOverLimit, false);
  assert.equal(under.ignoredChars, 0);
  assert.equal(under.limit, 15000);

  const equal = analyzeJdLength("b".repeat(15000), JD_MAX_CHARS);
  assert.equal(equal.isOverLimit, false);
  assert.equal(equal.ignoredChars, 0);

  const over = analyzeJdLength("c".repeat(15250), JD_MAX_CHARS);
  assert.equal(over.isOverLimit, true);
  assert.equal(over.ignoredChars, 250);
});

test("trimJdHead keeps text unchanged under/equal and slices over limit", () => {
  const exact = "x".repeat(15000);
  const unchanged = trimJdHead(exact, JD_MAX_CHARS);
  assert.equal(unchanged.wasTruncated, false);
  assert.equal(unchanged.text, exact);

  const longText = "HEAD-" + "x".repeat(15500) + "-TAIL";
  const trimmed = trimJdHead(longText, JD_MAX_CHARS);
  assert.equal(trimmed.wasTruncated, true);
  assert.equal(trimmed.finalLength, 15000);
  assert.equal(trimmed.ignoredChars, longText.length - 15000);
  assert.ok(trimmed.text.startsWith("HEAD-"));
});

test("trimJdHeadAndTail preserves first and last parts within limit", () => {
  const longText = "START_SUMMARY_" + "m".repeat(16000) + "_END_MUST_HAVE_SQL";
  const trimmed = trimJdHeadAndTail(longText, JD_MAX_CHARS);
  assert.equal(trimmed.wasTruncated, true);
  assert.equal(trimmed.strategy, "head_tail");
  assert.ok(trimmed.finalLength <= 15000);
  assert.ok(trimmed.text.startsWith("START_SUMMARY_"));
  assert.ok(trimmed.text.endsWith("_END_MUST_HAVE_SQL"));
  assert.ok(trimmed.text.includes("\n...\n"));
});

test("trimJdHead and trimJdHeadAndTail snap to sentence boundaries when available (#1998)", () => {
  const s1 = "First requirement covers backend Python microservices.";
  const s2 = "Second requirement covers PostgreSQL and REST APIs.";
  const s3 = "Third requirement has long trailing perks text.";
  const full = `${s1} ${s2} ${s3}`;
  const headLimit = s1.length + 1 + s2.length + 15;
  const trimmed = trimJdHead(full, headLimit);
  assert.equal(trimmed.wasTruncated, true);
  assert.equal(trimmed.sentenceBoundary, true);
  assert.ok(trimmed.text.endsWith("PostgreSQL and REST APIs."));
});
