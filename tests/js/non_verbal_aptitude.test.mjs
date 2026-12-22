import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const {
  filterNonVerbalQuestions,
  evaluateAnswer,
  formatMmSs,
} = require("../../static/js/non_verbal_aptitude.js");

const SAMPLE_NV = [
  {
    id: "nv-ser-01",
    subtype: "figure_series",
    difficulty: "easy",
    correct_index: 0,
    explanation: "Rotates 45 degrees clockwise each frame.",
  },
  {
    id: "nv-mir-09",
    subtype: "mirror_image",
    difficulty: "hard",
    correct_index: 1,
    explanation: "Reflects horizontally across the vertical mirror line.",
  },
];

test("filterNonVerbalQuestions filters cleanly by subtype and difficulty", () => {
  assert.equal(filterNonVerbalQuestions(SAMPLE_NV, "all", "all").length, 2);
  assert.equal(filterNonVerbalQuestions(SAMPLE_NV, "figure_series", "all").length, 1);
  assert.equal(filterNonVerbalQuestions(SAMPLE_NV, "all", "hard").length, 1);
  assert.equal(filterNonVerbalQuestions(SAMPLE_NV, "odd_one_out", "all").length, 0);
});

test("evaluateAnswer checks selection and returns pattern explanation", () => {
  const right = evaluateAnswer(SAMPLE_NV[0], 0);
  assert.equal(right.isCorrect, true);
  assert.match(right.explanation, /45 degrees/);

  const wrong = evaluateAnswer(SAMPLE_NV[1], 0);
  assert.equal(wrong.isCorrect, false);
  assert.match(wrong.explanation, /vertical mirror/);
  assert.equal(formatMmSs(125), "02:05");
});
