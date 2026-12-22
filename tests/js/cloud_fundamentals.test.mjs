import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const {
  filterCloudQuestions,
  scoreCloudQuizAnswers,
  evaluateSpokenCloudAnswer,
  safeHttpUrl,
} = require("../../static/js/cloud_fundamentals.js");

const SAMPLE_CLOUD_QUESTIONS = [
  {
    id: "cf-1",
    topic: "containers",
    difficulty: "easy",
    choices: ["VMs", "Containers", "BIOS", "DNS"],
    correct_index: 1,
    explanation: "Containers share the host OS kernel via namespaces and cgroups.",
    resource_title: "Docker Overview",
    resource_url: "https://docs.docker.com/get-started/overview/",
    key_concepts: ["shared kernel", "namespaces"],
  },
  {
    id: "cf-2",
    topic: "serverless",
    difficulty: "medium",
    choices: ["Hot start", "Cold start", "Sticky port", "Swap"],
    correct_index: 1,
    explanation: "Provisioning a new runtime environment causes a cold start.",
    resource_title: "Lambda Runtime",
    resource_url: "https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtime-environment.html",
    key_concepts: ["cold start", "sandbox initialization"],
  },
];

test("filterCloudQuestions filters by sub-topic and difficulty", () => {
  assert.equal(filterCloudQuestions(SAMPLE_CLOUD_QUESTIONS, "all", "all").length, 2);
  assert.equal(filterCloudQuestions(SAMPLE_CLOUD_QUESTIONS, "containers", "all").length, 1);
  assert.equal(filterCloudQuestions(SAMPLE_CLOUD_QUESTIONS, "all", "medium").length, 1);
});

test("scoreCloudQuizAnswers scores deterministically without AI calls and links resource", () => {
  const res = scoreCloudQuizAnswers(SAMPLE_CLOUD_QUESTIONS, { "cf-1": 1, "cf-2": 0 });
  assert.equal(res.scoredWithoutAi, true);
  assert.equal(res.correctCount, 1);
  assert.equal(res.total, 2);
  assert.equal(res.percentage, 50);
  assert.equal(res.details[0].resourceUrl, "https://docs.docker.com/get-started/overview/");
  assert.equal(safeHttpUrl("javascript:alert(1)"), "#");
});

test("evaluateSpokenCloudAnswer returns concept coverage, explanation, and resource link", () => {
  const fb = evaluateSpokenCloudAnswer(
    SAMPLE_CLOUD_QUESTIONS[1],
    "A cold start happens during sandbox initialization."
  );
  assert.equal(fb.scoredWithoutAi, true);
  assert.equal(fb.coveragePct, 100);
  assert.match(fb.explanation, /cold start/);
  assert.match(fb.resourceUrl, /^https:\/\//);
});
