import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { extractJobDescriptionFromPage } = require("../../browser_extension/extractor.js");

function makeDoc(map = {}, bodyText = "") {
  return {
    querySelector(sel) {
      return map[sel] ? { innerText: map[sel], textContent: map[sel] } : null;
    },
    body: { innerText: bodyText, textContent: bodyText },
  };
}

test("prefers explicit user text selection", () => {
  const doc = makeDoc({ ".jobs-description__content": "Long job description text ".repeat(5) });
  const win = { getSelection: () => "Selected snippet from user" };
  assert.equal(extractJobDescriptionFromPage(doc, win), "Selected snippet from user");
});

test("extracts LinkedIn job description selector", () => {
  const expected = "Senior Software Engineer building distributed Python systems and REST APIs.";
  const doc = makeDoc({ ".jobs-description__content": expected });
  assert.equal(extractJobDescriptionFromPage(doc, {}), expected);
});

test("extracts Indeed job description selector", () => {
  const expected = "Backend Developer role working with Flask, PostgreSQL, Docker, and cloud APIs.";
  const doc = makeDoc({ "#jobDescriptionText": expected });
  assert.equal(extractJobDescriptionFromPage(doc, {}), expected);
});

test("falls back to body text when no selector matches", () => {
  const doc = makeDoc({}, "Fallback body text for a campus placement posting.");
  assert.equal(extractJobDescriptionFromPage(doc, {}), "Fallback body text for a campus placement posting.");
});
