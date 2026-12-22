import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const {
  filterQuestions,
  scoreQuizAnswers,
  evaluateExplainAloudNotes,
} = require("../../static/js/web_fundamentals.js");

const SAMPLE_QUESTIONS = [
  {
    id: "q-html-1",
    topic: "semantic_html",
    difficulty: "easy",
    choices: ["<button>", "<div>", "<span>", "<b>"],
    correct_index: 0,
    model_answer: "Use native <button> for focus and keyboard activation.",
    key_concepts: ["keyboard", "button role"],
  },
  {
    id: "q-js-1",
    topic: "js_closures_async",
    difficulty: "hard",
    choices: ["macrotask", "microtask", "paint", "reflow"],
    correct_index: 1,
    model_answer: "Promise callbacks drain in the microtask queue first.",
    key_concepts: ["microtask queue", "event loop"],
  },
];

test("filterQuestions filters cleanly by topic and difficulty", () => {
  assert.equal(filterQuestions(SAMPLE_QUESTIONS, "all", "all").length, 2);
  assert.equal(filterQuestions(SAMPLE_QUESTIONS, "semantic_html", "all").length, 1);
  assert.equal(filterQuestions(SAMPLE_QUESTIONS, "all", "hard").length, 1);
  assert.equal(filterQuestions(SAMPLE_QUESTIONS, "semantic_html", "hard").length, 0);
});

test("scoreQuizAnswers scores deterministically without AI calls", () => {
  const result = scoreQuizAnswers(SAMPLE_QUESTIONS, { "q-html-1": 0, "q-js-1": 2 });
  assert.equal(result.scoredWithoutAi, true);
  assert.equal(result.correctCount, 1);
  assert.equal(result.total, 2);
  assert.equal(result.percentage, 50);
  assert.equal(result.details[0].isCorrect, true);
  assert.equal(result.details[1].isCorrect, false);
});

test("evaluateExplainAloudNotes checks key concepts and returns model answer", () => {
  const fb = evaluateExplainAloudNotes(
    SAMPLE_QUESTIONS[1],
    "The event loop clears the microtask queue before macrotasks."
  );
  assert.equal(fb.scoredWithoutAi, true);
  assert.equal(fb.coveragePct, 100);
  assert.match(fb.modelAnswer, /microtask queue/);
});
