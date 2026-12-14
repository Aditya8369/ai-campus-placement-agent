document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("portfolioAuditForm");
    const submitBtn = document.getElementById("btnRunPortfolioAudit");
    const alertBanner = document.getElementById("auditAlertBanner");
    const resultsSection = document.getElementById("portfolioAuditResultsSection");
    const verdictHeading = document.getElementById("auditVerdictHeading");
    const passedBadge = document.getElementById("auditPassedRatioBadge");
    const scoreDisplay = document.getElementById("auditNumericScore");
    const cardsContainer = document.getElementById("auditChecklistCardsContainer");
    const downloadBtn = document.getElementById("btnDownloadAuditJson");

    let latestReport = null;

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

    function renderChecklist(report) {
        if (!resultsSection || !cardsContainer) return;

        resultsSection.classList.remove("d-none");
        if (verdictHeading) verdictHeading.textContent = report.verdict || "";
        if (passedBadge) {
            passedBadge.textContent = `${report.passed_count} / ${report.total_checks} Passed`;
            passedBadge.className =
                report.passed_count === report.total_checks
                    ? "badge bg-success fs-6"
                    : "badge bg-warning text-dark fs-6";
        }
        if (scoreDisplay) scoreDisplay.textContent = `${report.score}%`;

        cardsContainer.innerHTML = (report.checks || [])
            .map((chk) => {
                const badgeHtml = chk.passed
                    ? '<span class="badge bg-success">PASS</span>'
                    : '<span class="badge bg-danger">FAIL</span>';

                const issuesHtml =
                    Array.isArray(chk.issues) && chk.issues.length
                        ? `<ul class="small text-danger mb-2 ps-3">${chk.issues
                            .map((iss) => `<li>${escapeHtml(iss)}</li>`)
                            .join("")}</ul>`
                        : "";

                return `
          <article class="card shadow-sm ${chk.passed ? "border-success" : "border-danger"}">
            <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
              <div class="form-check mb-0">
                <input
                  class="form-check-input"
                  type="checkbox"
                  id="chk-${escapeHtml(chk.id)}"
                  ${chk.passed ? "checked" : ""}>
                <label class="form-check-label fw-bold" for="chk-${escapeHtml(chk.id)}">
                  ${escapeHtml(chk.title)}
                </label>
              </div>
              <div class="d-flex align-items-center gap-2">
                <span class="small text-muted">Weight: ${chk.weight}%</span>
                ${badgeHtml}
              </div>
            </div>
            <div class="card-body">
              ${issuesHtml}
              <div class="small text-muted mb-0">
                <strong>Remediation Tip:</strong> ${escapeHtml(chk.remediation)}
              </div>
            </div>
          </article>`;
            })
            .join("");
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const resume_text = document.getElementById("auditResumeText")?.value || "";
            const project_descriptions = document.getElementById("auditProjectDescriptions")?.value || "";

            submitBtn.disabled = true;
            const origLabel = submitBtn.textContent;
            submitBtn.textContent = "Auditing...";

            try {
                const resp = await fetch("/api/portfolio/audit", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify({ resume_text, project_descriptions }),
                });
                const data = await resp.json();
                if (!resp.ok || !data.success) {
                    showBanner("danger", data.message || "Could not run portfolio readiness audit.");
                    return;
                }

                if (alertBanner) alertBanner.classList.add("d-none");
                latestReport = data;
                renderChecklist(data);
                resultsSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
            } catch (err) {
                showBanner("danger", "Network error while running checklist audit.");
            } finally {
                submitBtn.disabled = false;
                submitBtn.textContent = origLabel;
            }
        });
    }

    if (downloadBtn) {
        downloadBtn.addEventListener("click", () => {
            if (!latestReport) return;
            const blob = new Blob([JSON.stringify(latestReport, null, 2)], {
                type: "application/json",
            });
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "portfolio_readiness_audit.json";
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
