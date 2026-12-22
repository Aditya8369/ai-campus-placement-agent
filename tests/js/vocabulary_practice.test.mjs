import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const {
  filterVocabularyWords,
  badgeClassForStatus,
} = require("../../static/js/vocabulary_practice.js");

const SAMPLE_WORDS = [
  {
    id: "voc-001",
    word: "articulate",
    category: "business_interview",
    meaning: "To express ideas clearly and coherently.",
    example: "She articulated trade-offs clearly.",
    common_confusions: "Avoid confusing with ambiguous.",
  },
  {
    id: "voc-061",
    word: "affect",
    category: "commonly_confused",
    meaning: "To influence or produce a change in something.",
    example: "Latency can affect conversion.",
    common_confusions: "Often confused with effect.",
  },
];

test("filterVocabularyWords filters by category and search text", () => {
  assert.equal(filterVocabularyWords(SAMPLE_WORDS, "all", "").length, 2);
  assert.equal(filterVocabularyWords(SAMPLE_WORDS, "business_interview", "").length, 1);
  assert.equal(filterVocabularyWords(SAMPLE_WORDS, "all", "latency").length, 1);
  assert.equal(filterVocabularyWords(SAMPLE_WORDS, "business_interview", "effect").length, 0);
});

test("badgeClassForStatus maps SRS statuses to Bootstrap subtle classes", () => {
  assert.match(badgeClassForStatus("mastered"), /success/);
  assert.match(badgeClassForStatus("needs_review"), /danger/);
  assert.match(badgeClassForStatus("learning"), /info/);
  assert.match(badgeClassForStatus("new"), /light/);
});
