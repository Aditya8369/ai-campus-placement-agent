/**
 * Extract selected text or main job-posting text from the active page.
 * Runs only when explicitly invoked by a user click.
 */
function extractJobDescriptionFromPage(doc, win) {
  const MAX_CHARS = 15000;
  const selection = win && typeof win.getSelection === "function"
    ? String(win.getSelection() || "").trim()
    : "";
  if (selection.length > 0) {
    return selection.slice(0, MAX_CHARS);
  }

  const SITE_SELECTORS = [
    // LinkedIn
    ".jobs-description__content",
    ".jobs-box__html-content",
    ".show-more-less-html__markup",
    // Indeed
    "#jobDescriptionText",
    ".jobsearch-jobDescriptionText",
    // Internshala
    "#internship_details",
    ".internship_details",
    ".detail_view",
    // Naukri
    ".job-desc",
    // Superset
    ".job-description-content",
    "[data-testid='job-description']",
    ".superset-jd",
    // Wellfound (AngelList)
    "[data-test='JobDescription']",
    ".styles_description__36q7q",
    // Greenhouse / Lever
    ".posting-page .section-wrapper",
    "#content .section-wrapper",
    // Generic semantic fallback
    "main",
    "article"
  ];

  for (const selector of SITE_SELECTORS) {
    const el = doc.querySelector(selector);
    if (el) {
      const text = String(el.innerText || el.textContent || "").trim();
      if (text.length >= 40) {
        return text.slice(0, MAX_CHARS);
      }
    }
  }

  const bodyText = doc.body ? String(doc.body.innerText || doc.body.textContent || "").trim() : "";
  return bodyText.slice(0, MAX_CHARS);
}

if (typeof window !== "undefined") {
  window.extractJobDescriptionFromPage = extractJobDescriptionFromPage;
}
if (typeof module !== "undefined" && module.exports) {
  module.exports = { extractJobDescriptionFromPage };
}
