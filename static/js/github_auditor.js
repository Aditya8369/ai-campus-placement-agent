document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("githubAuditorForm");
    const readmeInput = document.getElementById("ghReadmeTextarea");
    const sampleBtn = document.getElementById("btnLoadWeakReadmeSample");
    const downloadBtn = document.getElementById("btnDownloadReadmeSkeleton");
    const copySkeletonBtn = document.getElementById("btnCopyReadmeSkeleton");
    const skeletonTextarea = document.getElementById("generatedReadmeSkeletonTextarea");
    const resultsSection = document.getElementById("ghAuditResultsSection");
    const checklistBox = document.getElementById("ghChecklistBreakdownContainer");
    const alertBanner = document.getElementById("ghAuditorAlertBanner");

    const MINIMAL_README_SAMPLE =
        "# CampusQuest\n\nA web app built for college students to share notes and track events.\n\n## Features\n- User login\n- Event board\n\nBuilt with Python and React.";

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

    function collectPayload() {
        const formData = new FormData(form);
        return Object.fromEntries(formData.entries());
    }

    function renderAuditReport(report) {
        if (!report || !resultsSection) return;
        resultsSection.classList.remove("d-none");

        const s = report.summary;
        document.getElementById("statGhReadinessScore").textContent = `${s.readiness_score} / 100`;
        document.getElementById("statGhPassedChecks").textContent = `${s.passed_count} / ${s.total_checks}`;
        document.getElementById("statGhMissingChecks").textContent = String(s.missing_count);

        if (skeletonTextarea) {
            skeletonTextarea.value = report.generated_readme_skeleton || "";
        }

        if (checklistBox) {
            checklistBox.innerHTML = (report.checklist || [])
                .map(
                    (item) => `
          <div class="border rounded p-2 bg-body-tertiary small">
            <div class="d-flex justify-content-between align-items-center mb-1">
              <strong>${escapeHtml(item.label)}</strong>
              <span class="badge ${item.passed ? "bg-success" : "bg-danger"}">
                ${item.passed ? `Pass (+${item.weight} pts)` : `Missing (0/${item.weight} pts)`}
              </span>
            </div>
            ${item.remediation
                            ? `<div class="text-muted">${escapeHtml(item.remediation)}</div>`
                            : '<div class="text-success">Verified in README.md</div>'
                        }
          </div>`
                )
                .join("");
        }
    }

    if (sampleBtn && readmeInput) {
        sampleBtn.addEventListener("click", () => {
            readmeInput.value = MINIMAL_README_SAMPLE;
            const repoNameEl = document.getElementById("ghRepoName");
            if (repoNameEl && !repoNameEl.value) repoNameEl.value = "CampusQuest";
        });
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const resp = await fetch("/api/github-auditor/audit", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(collectPayload()),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not audit README.md content.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            renderAuditReport(data.report);
        });
    }

    if (copySkeletonBtn && skeletonTextarea) {
        copySkeletonBtn.addEventListener("click", async () => {
            try {
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    await navigator.clipboard.writeText(skeletonTextarea.value);
                }
                const orig = copySkeletonBtn.textContent;
                copySkeletonBtn.textContent = "Copied!";
                setTimeout(() => {
                    copySkeletonBtn.textContent = orig;
                }, 1500);
            } catch (err) {
                showBanner("danger", "Unable to access clipboard.");
            }
        });
    }

    if (downloadBtn) {
        downloadBtn.addEventListener("click", async () => {
            const resp = await fetch("/api/github-auditor/skeleton.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(collectPayload()),
            });
            if (!resp.ok) return;

            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "README.md";
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
