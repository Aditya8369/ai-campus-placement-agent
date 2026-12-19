(function () {
  "use strict";

  const root = document.getElementById("codeReviewPracticeRoot");
  if (!root) return;

  let diffs = [];
  try {
    const rawEl = document.getElementById("codeReviewDiffsData");
    diffs = rawEl ? JSON.parse(rawEl.textContent || "[]") : [];
  } catch (_) {
    diffs = [];
  }

  let currentIdx = 0;

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.getAttribute("content")) return meta.getAttribute("content");
    return root.getAttribute("data-csrf-token") || "";
  }

  function escapeHtml(txt) {
    return String(txt || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  const filterLang = document.getElementById("crFilterLanguage");
  const filterDiff = document.getElementById("crFilterDifficulty");
  const filterCat = document.getElementById("crFilterCategory");
  const countLabel = document.getElementById("crDiffCountLabel");
  const btnPrev = document.getElementById("btnPrevDiff");
  const btnNext = document.getElementById("btnNextDiff");
  const langBadge = document.getElementById("crLangBadge");
  const diffBadge = document.getElementById("crDiffBadge");
  const filePathEl = document.getElementById("crFilePath");
  const titleEl = document.getElementById("crDiffTitle");
  const issueCountHint = document.getElementById("crIssueCountHint");
  const contextEl = document.getElementById("crDiffContext");
  const linesBody = document.getElementById("crDiffLinesBody");
  const form = document.getElementById("crSubmissionForm");
  const reviewInput = document.getElementById("crReviewIssuesInput");
  const btnClear = document.getElementById("btnClearReview");
  const errorBanner = document.getElementById("crErrorBanner");
  const resultsPanel = document.getElementById("crResultsPanel");

  function renderActiveDiff(idx) {
    if (!diffs.length) {
      if (linesBody) linesBody.innerHTML = '<tr><td colspan="3" class="text-center text-muted py-3">No diffs match the selected filters.</td></tr>';
      if (titleEl) titleEl.textContent = "No matching diffs";
      if (btnPrev) btnPrev.disabled = true;
      if (btnNext) btnNext.disabled = true;
      if (countLabel) countLabel.textContent = "0 diff(s)";
      return;
    }

    currentIdx = Math.max(0, Math.min(diffs.length - 1, idx));
    const item = diffs[currentIdx];

    if (countLabel) countLabel.textContent = `${currentIdx + 1} / ${diffs.length} diffs`;
    if (langBadge) langBadge.textContent = item.language || "";
    if (diffBadge) diffBadge.textContent = item.difficulty || "";
    if (filePathEl) filePathEl.textContent = item.file_path || "";
    if (titleEl) titleEl.textContent = item.title || "";
    if (issueCountHint) issueCountHint.textContent = `Find ${item.expected_issue_count} planted issue(s)`;
    if (contextEl) contextEl.textContent = item.context || "";

    if (linesBody) {
      linesBody.innerHTML = (item.diff_lines || [])
        .map((dl) => {
          const rowCls = dl.type === "added" ? "table-success" : (dl.type === "removed" ? "table-danger" : "bg-white");
          const chgLabel = dl.type === "added" ? "Added line" : (dl.type === "removed" ? "Removed line" : "Context line");
          const chgSym = dl.type === "added" ? "+" : (dl.type === "removed" ? "-" : " ");
          return `
            <tr class="${rowCls}">
              <td class="text-muted text-end user-select-none">${escapeHtml(String(dl.line ?? ""))}</td>
              <td class="text-center fw-bold user-select-none" aria-label="${chgLabel}">${chgSym}</td>
              <td><pre class="mb-0" style="white-space: pre-wrap;">${escapeHtml(dl.text || "")}</pre></td>
            </tr>
          `;
        })
        .join("");
    }

    if (btnPrev) btnPrev.disabled = currentIdx === 0;
    if (btnNext) btnNext.disabled = currentIdx >= diffs.length - 1;
    if (resultsPanel) {
      resultsPanel.classList.add("d-none");
      resultsPanel.innerHTML = "";
    }
    if (errorBanner) errorBanner.classList.add("d-none");
    if (reviewInput) reviewInput.value = "";
  }

  async function applyFilters() {
    const lang = filterLang ? filterLang.value : "all";
    const diff = filterDiff ? filterDiff.value : "all";
    const cat = filterCat ? filterCat.value : "all";
    try {
      const qs = new URLSearchParams({ language: lang, difficulty: diff, category: cat }).toString();
      const res = await fetch(`/api/coding-practice/code-review/diffs?${qs}`);
      const data = await res.json();
      if (res.ok && data.success) {
        diffs = data.diffs || [];
        renderActiveDiff(0);
      }
    } catch (_) {}
  }

  if (filterLang) filterLang.addEventListener("change", applyFilters);
  if (filterDiff) filterDiff.addEventListener("change", applyFilters);
  if (filterCat) filterCat.addEventListener("change", applyFilters);
  if (btnPrev) btnPrev.addEventListener("click", () => renderActiveDiff(currentIdx - 1));
  if (btnNext) btnNext.addEventListener("click", () => renderActiveDiff(currentIdx + 1));
  if (btnClear && reviewInput) {
    btnClear.addEventListener("click", () => {
      reviewInput.value = "";
      reviewInput.focus();
    });
  }

  function renderSubmissionResults(result) {
    if (!resultsPanel) return;
    const rowsHtml = (result.issue_results || [])
      .map((iss) => {
        const badgeCls =
          iss.status === "matched"
            ? "bg-success"
            : (iss.status === "partial" ? "bg-warning text-dark" : "bg-secondary");
        const statusText =
          iss.status === "matched"
            ? "Full Match (+1.0)"
            : (iss.status === "partial" ? "Partial Credit (+0.5)" : "Missed (+0.0)");
        return `
          <div class="p-3 rounded-3 border bg-light-subtle mb-2">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-1">
              <div>
                <span class="badge bg-info-subtle text-info-emphasis border rounded-pill text-capitalize me-1">${escapeHtml(iss.category)}</span>
                <span class="badge bg-light text-muted border me-1">Line ${escapeHtml(iss.line_hint)}</span>
                <strong class="text-dark">${escapeHtml(iss.title)}</strong>
              </div>
              <span class="badge rounded-pill ${badgeCls}">${statusText}</span>
            </div>
            ${iss.matched_by ? `<div class="small text-primary mb-1">Matched your comment: "${escapeHtml(iss.matched_by)}"</div>` : ""}
            <p class="small text-secondary mb-0"><strong>Explanation:</strong> ${escapeHtml(iss.explanation)}</p>
          </div>
        `;
      })
      .join("");

    resultsPanel.innerHTML = `
      <div class="p-3 rounded-4 border bg-white shadow-xs">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <h3 class="h6 fw-bold mb-0">Review Score &amp; Planted Issue Explanations</h3>
          <span class="badge bg-primary rounded-pill px-3 py-2 fs-6">
            ${result.earned_points} / ${result.max_points} pts (${result.score_pct}%)
          </span>
        </div>
        <div class="small text-secondary mb-3">
          Matched: <strong>${result.matched_count}</strong> &bull;
          Partial Credit: <strong>${result.partial_count}</strong> &bull;
          Missed: <strong>${result.missed_count}</strong>
        </div>
        ${rowsHtml}
      </div>
    `;
    resultsPanel.classList.remove("d-none");
  }

  if (form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!diffs.length || !reviewInput) return;
      const activeDiff = diffs[currentIdx];
      try {
        const headers = { "Content-Type": "application/json" };
        const csrf = getCsrfToken();
        if (csrf) headers["X-CSRFToken"] = csrf;
        const res = await fetch("/api/coding-practice/code-review/submit", {
          method: "POST",
          headers,
          body: JSON.stringify({
            diff_id: activeDiff.id,
            issues_text: reviewInput.value,
          }),
        });
        const data = await res.json();
        if (!res.ok || !data.success) {
          throw new Error(data.error || "Could not evaluate review submission.");
        }
        if (errorBanner) errorBanner.classList.add("d-none");
        renderSubmissionResults(data.result);
      } catch (err) {
        if (errorBanner) {
          errorBanner.textContent = err.message || "Error submitting review.";
          errorBanner.classList.remove("d-none");
        }
      }
    });
  }

  renderActiveDiff(0);
})();
