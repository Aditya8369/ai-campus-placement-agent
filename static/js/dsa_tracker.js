document.addEventListener("DOMContentLoaded", () => {
    const companySelect = document.getElementById("dsaCompanySelect");
    const exportBtn = document.getElementById("btnExportDsaJson");
    const saveAllBtn = document.getElementById("btnSaveAllDsaProgress");
    const alertBanner = document.getElementById("dsaAlertBanner");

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

    function renderReadinessState(report) {
        if (!report) return;

        const companyLabel = document.getElementById("selectedCompanyLabel");
        const pctEl = document.getElementById("overallReadinessPct");
        const barEl = document.getElementById("overallReadinessBar");
        const bandEl = document.getElementById("readinessBandText");
        const gapsBadge = document.getElementById("priorityGapsCountBadge");
        const gapsList = document.getElementById("priorityGapsList");

        if (companyLabel) companyLabel.textContent = report.company;
        if (pctEl) pctEl.textContent = `${report.overall_readiness_pct}%`;
        if (barEl) {
            barEl.style.width = `${report.overall_readiness_pct}%`;
            barEl.setAttribute("aria-valuenow", String(report.overall_readiness_pct));
        }
        if (bandEl) bandEl.textContent = report.readiness_band || "";

        if (exportBtn) {
            exportBtn.href = `/api/dsa/export?company=${encodeURIComponent(report.company)}`;
        }

        const gaps = report.under_practiced_high_weight_topics || [];
        if (gapsBadge) {
            gapsBadge.textContent = `${gaps.length} Priority Gap(s)`;
        }
        if (gapsList) {
            if (gaps.length > 0) {
                const items = gaps
                    .map(
                        (g) =>
                            `<li><strong>${escapeHtml(g.name)}</strong> (Company Weight: ${g.company_weight_pct}% — Current Mastery: ${g.mastery_pct}%)</li>`
                    )
                    .join("");
                gapsList.innerHTML = `<ul class="mb-0 ps-3">${items}</ul>`;
            } else {
                gapsList.innerHTML = `<p class="text-success mb-0">All high-weight topics for ${escapeHtml(
                    report.company
                )} are at or above ${report.under_practiced_threshold_pct}% mastery!</p>`;
            }
        }

        if (report.totals) {
            document.getElementById("totalSolvedSummary").textContent = String(report.totals.all);
            document.getElementById("totalEasySummary").textContent = String(report.totals.easy);
            document.getElementById("totalMediumSummary").textContent = String(report.totals.medium);
            document.getElementById("totalHardSummary").textContent = String(report.totals.hard);
        }

        (report.topics || []).forEach((t) => {
            const row = document.querySelector(`tr[data-topic-id="${t.topic_id}"]`);
            if (!row) return;

            row.classList.toggle("table-warning", Boolean(t.is_under_practiced_high_weight));

            const titleDiv = row.querySelector("td:first-child .fw-semibold");
            if (titleDiv) {
                const existingPill = titleDiv.querySelector(".priority-gap-pill");
                if (t.is_under_practiced_high_weight && !existingPill) {
                    const pill = document.createElement("span");
                    pill.className = "badge bg-danger ms-1 priority-gap-pill";
                    pill.textContent = "High-Weight Gap";
                    titleDiv.appendChild(pill);
                } else if (!t.is_under_practiced_high_weight && existingPill) {
                    existingPill.remove();
                }
            }

            const weightCell = row.querySelector(".topic-weight-cell");
            if (weightCell) weightCell.textContent = `${t.company_weight_pct}%`;

            const masteryText = row.querySelector(".topic-mastery-text");
            if (masteryText) masteryText.textContent = `${t.mastery_pct}%`;

            const contribText = row.querySelector(".topic-contrib-text");
            if (contribText) contribText.textContent = `+${t.weighted_contribution}% OA`;

            const bar = row.querySelector(".topic-mastery-bar");
            if (bar) {
                bar.style.width = `${t.mastery_pct}%`;
                bar.className = `progress-bar topic-mastery-bar ${t.is_under_practiced_high_weight ? "bg-warning" : "bg-success"
                    }`;
            }
        });
    }

    function collectAllTopicEntries() {
        const rows = document.querySelectorAll("#dsaMatrixTableBody tr[data-topic-id]");
        return Array.from(rows).map((row) => {
            const tid = row.dataset.topicId;
            const easy = parseInt(row.querySelector('[data-difficulty="easy"]')?.value || "0", 10);
            const medium = parseInt(row.querySelector('[data-difficulty="medium"]')?.value || "0", 10);
            const hard = parseInt(row.querySelector('[data-difficulty="hard"]')?.value || "0", 10);
            return {
                topic_id: tid,
                easy_solved: Number.isNaN(easy) ? 0 : easy,
                medium_solved: Number.isNaN(medium) ? 0 : medium,
                hard_solved: Number.isNaN(hard) ? 0 : hard,
            };
        });
    }

    async function saveAllProgress() {
        const company = companySelect ? companySelect.value : "General SDE";
        const topics = collectAllTopicEntries();

        const resp = await fetch("/api/dsa/progress", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify({ company, topics }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Could not save DSA progress.");
            return;
        }

        if (alertBanner) alertBanner.classList.add("d-none");
        renderReadinessState(data);
    }

    if (companySelect) {
        companySelect.addEventListener("change", async () => {
            const company = companySelect.value;
            const resp = await fetch(`/api/dsa/readiness?company=${encodeURIComponent(company)}`);
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderReadinessState(data);
            }
        });
    }

    document.querySelectorAll(".dsa-count-input").forEach((input) => {
        input.addEventListener("change", saveAllProgress);
    });

    if (saveAllBtn) {
        saveAllBtn.addEventListener("click", async () => {
            saveAllBtn.disabled = true;
            const orig = saveAllBtn.textContent;
            saveAllBtn.textContent = "Saving...";
            try {
                await saveAllProgress();
                showBanner("success", "DSA topic progress saved and OA readiness score updated.");
            } finally {
                saveAllBtn.disabled = false;
                saveAllBtn.textContent = orig;
            }
        });
    }
});
