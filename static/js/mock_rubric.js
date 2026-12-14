document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("mockRubricForm");
    const liveBadge = document.getElementById("livePreviewWeightedScoreBadge");
    const historyList = document.getElementById("mockScorecardsHistoryList");
    const alertBanner = document.getElementById("rubricAlertBanner");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function escapeHtml(val) {
        const div = document.createElement("div");
        div.textContent = val == null ? "" : String(val);
        return div.innerHTML;
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function updateLiveWeightedPreview() {
        let weighted = 0.0;
        document.querySelectorAll(".rubric-dim-select").forEach((sel) => {
            const val = parseFloat(sel.value || "3");
            const weight = parseFloat(sel.dataset.weight || "0.2");
            weighted += val * weight;
        });
        const pct = ((weighted / 5.0) * 100.0).toFixed(1);
        if (liveBadge) {
            liveBadge.textContent = `Live Preview: ${weighted.toFixed(2)} / 5.00 (${pct}%)`;
        }
    }

    document.querySelectorAll(".rubric-dim-select").forEach((sel) => {
        sel.addEventListener("change", updateLiveWeightedPreview);
    });

    function renderHistory(history) {
        if (!history) return;
        const s = history.summary;
        document.getElementById("kpiRubricTotalSessions").textContent = String(s.total_sessions);
        document.getElementById(
            "kpiRubricAvgScore"
        ).textContent = `${s.avg_weighted_score_5} / 5.0 (${s.avg_readiness_pct}%)`;
        document.getElementById("kpiRubricBestScore").textContent = `${s.best_weighted_score_5} / 5.0`;
        document.getElementById("kpiRubricWeakestDim").textContent = s.latest_focus_area;

        if (!historyList) return;
        const items = history.scorecards || [];
        if (!items.length) {
            historyList.innerHTML =
                '<p class="text-center text-muted py-3 mb-0">No mock interview scorecards recorded yet.</p>';
            return;
        }

        historyList.innerHTML = items
            .map((sc) => {
                const scores = sc.scores || {};
                return `
          <article class="border rounded p-3">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2 pb-2 border-bottom">
              <div>
                <h3 class="h6 fw-bold mb-0">${escapeHtml(
                    sc.problem_title
                )} <span class="badge bg-light text-dark border ms-1">${escapeHtml(
                    sc.topic_tag
                )}</span></h3>
                <small class="text-muted">${escapeHtml(sc.evaluator_mode)} (${escapeHtml(
                    sc.evaluator_name
                )}) • ${escapeHtml((sc.created_at || "").slice(0, 10))}</small>
              </div>
              <div class="d-flex align-items-center gap-2">
                <span class="badge bg-primary font-monospace">${sc.weighted_score_5} / 5.0 (${sc.readiness_pct
                    }%)</span>
                <span class="badge bg-success">${escapeHtml(sc.verdict_label)}</span>
                <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2 btn-delete-scorecard" data-id="${escapeHtml(
                        sc.id
                    )}">Delete</button>
              </div>
            </div>
            <div class="small text-muted mb-1">
              <strong>Ratings:</strong>
              Clarification ${scores.problem_clarification}/5 •
              Optimal Progression ${scores.algorithmic_progression}/5 •
              Edge Cases ${scores.edge_case_verification}/5 •
              Complexity ${scores.complexity_analysis}/5 •
              Modularity ${scores.code_modularity}/5
            </div>
            <div class="small">
              <strong class="text-warning-emphasis">Coaching Focus:</strong> ${escapeHtml(
                        sc.weakest_dimension
                    )}
              ${sc.action_items
                        ? ` • <strong>Next Step:</strong> ${escapeHtml(sc.action_items)}`
                        : ""
                    }
            </div>
          </article>`;
            })
            .join("");
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(form);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/mock-rubric/scorecards", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not save mock interview scorecard.");
                return;
            }

            form.reset();
            updateLiveWeightedPreview();
            showBanner("success", `Saved scorecard for "${data.scorecard.problem_title}".`);
            renderHistory(data.history);
        });
    }

    if (historyList) {
        historyList.addEventListener("click", async (e) => {
            const delBtn = e.target.closest(".btn-delete-scorecard");
            if (!delBtn) return;
            const sid = delBtn.dataset.id;

            const resp = await fetch(`/api/mock-rubric/scorecards/${encodeURIComponent(sid)}`, {
                method: "DELETE",
                headers: {
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
            });
            const data = await resp.json();
            if (resp.ok && data.success) {
                showBanner("info", "Mock interview scorecard deleted.");
                renderHistory(data.history);
            }
        });
    }

    updateLiveWeightedPreview();
});
