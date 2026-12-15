document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("starStoryForm");
    const alertBanner = document.getElementById("starAlertBanner");
    const storiesContainer = document.getElementById("starStoriesListContainer");
    const filterCompSelect = document.getElementById("filterCompetencySelect");
    const filterMissingChk = document.getElementById("filterMissingMetricsOnly");
    const missingCounter = document.getElementById("missingMetricsCounter");
    const restoreInput = document.getElementById("inputRestoreStarJson");

    const resultTextarea = document.getElementById("starResult");
    const liveBadge = document.getElementById("liveMetricDetectorBadge");
    const livePanel = document.getElementById("liveDetectorPanel");

    const METRIC_REGEX = /(\b\d+(?:\.\d+)?\s*%|\b\d+(?:,\d{3})*(?:\.\d+)?\s*(?:x|ms|s|sec|seconds|mins|minutes|hours|hrs|days|users|requests|req\/s|qps|rps|records|rows|mb|gb|tb|kb|lakh|lakhs|crore|crores|k|m)\b|\$\s*\d+|\₹\s*\d+|\b(?:reduced|improved|increased|cut|boosted|saved|scaled|handled|processed)\b[^.!?\n]{0,35}\b\d+)/i;

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function escapeHtml(val) {
        const div = document.createElement("div");
        div.textContent = val == null ? "" : String(val);
        return div.innerHTML;
    }

    function showAlert(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function updateLiveMetricPreview() {
        if (!resultTextarea || !liveBadge || !livePanel) return;
        const text = resultTextarea.value.trim();
        if (!text) {
            liveBadge.className = "badge bg-secondary";
            liveBadge.textContent = "Metric Detector: Waiting for Result";
            livePanel.classList.add("d-none");
            return;
        }

        if (METRIC_REGEX.test(text)) {
            liveBadge.className = "badge bg-success";
            liveBadge.textContent = "Quantified Outcome Detected";
            livePanel.classList.add("d-none");
        } else {
            liveBadge.className = "badge bg-warning text-dark";
            liveBadge.textContent = "Missing Quantified Outcome";
            livePanel.textContent =
                "Weakness Detector Tip: Your Result currently has no numbers or percentages. Add a concrete metric (e.g., latency %, users served, or hours saved) for stronger interview impact.";
            livePanel.classList.remove("d-none");
        }
    }

    if (resultTextarea) {
        resultTextarea.addEventListener("input", updateLiveMetricPreview);
    }

    function renderStories(stories) {
        if (!storiesContainer) return;

        const missingCount = stories.filter(
            (s) => !s.diagnostics || !s.diagnostics.has_quantified_outcome
        ).length;
        if (missingCounter) {
            missingCounter.textContent = `${missingCount} Missing Quantified Outcomes`;
        }

        if (!stories.length) {
            storiesContainer.innerHTML = `
        <p class="text-center text-muted py-4 mb-0">
          No STAR stories match the selected filter.
        </p>`;
            return;
        }

        storiesContainer.innerHTML = stories
            .map((story) => {
                const diag = story.diagnostics || {};
                const hasMetric = Boolean(diag.has_quantified_outcome);
                const borderClass = hasMetric ? "" : "border-warning";
                const statusBadge = hasMetric
                    ? '<span class="badge bg-success">Quantified Outcome Verified</span>'
                    : '<span class="badge bg-warning text-dark">Missing Quantified Outcome</span>';

                const tagsHtml = (story.competency_labels || [])
                    .map((lbl) => `<span class="badge bg-secondary">${escapeHtml(lbl)}</span>`)
                    .join(" ");

                const warningsHtml =
                    Array.isArray(diag.warnings) && diag.warnings.length
                        ? `<div class="alert alert-warning py-2 px-3 small mb-0">
                 <strong>Weakness / Metric Detector:</strong> ${escapeHtml(diag.warnings.join(" "))}
               </div>`
                        : "";

                return `
          <article class="border rounded p-3 ${borderClass}" data-story-id="${escapeHtml(story.id)}">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
              <div>
                <h3 class="h6 fw-bold mb-1">${escapeHtml(story.title)}</h3>
                <div class="d-flex flex-wrap gap-1">${tagsHtml}</div>
              </div>
              <div class="d-flex align-items-center gap-2">
                ${statusBadge}
                <button
                  type="button"
                  class="btn btn-outline-danger btn-sm btn-delete-star"
                  data-id="${escapeHtml(story.id)}"
                  aria-label="Delete story ${escapeHtml(story.title)}">
                  Delete
                </button>
              </div>
            </div>
            <div class="row g-2 small mb-2">
              <div class="col-md-6"><strong>Situation:</strong> ${escapeHtml(story.situation)}</div>
              <div class="col-md-6"><strong>Task:</strong> ${escapeHtml(story.task)}</div>
              <div class="col-md-6"><strong>Action:</strong> ${escapeHtml(story.action)}</div>
              <div class="col-md-6"><strong>Result:</strong> ${escapeHtml(story.result)}</div>
            </div>
            ${warningsHtml}
          </article>`;
            })
            .join("");
    }

    async function refreshStories() {
        const params = new URLSearchParams({
            competency: filterCompSelect ? filterCompSelect.value : "all",
            missing_metrics: filterMissingChk && filterMissingChk.checked ? "true" : "false",
        });
        const resp = await fetch(`/api/star-stories?${params.toString()}`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            renderStories(data.stories);
        }
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const selectedComps = Array.from(
                document.querySelectorAll(".star-comp-checkbox:checked")
            ).map((cb) => cb.value);

            const payload = {
                title: document.getElementById("starTitle")?.value || "",
                competencies: selectedComps,
                situation: document.getElementById("starSituation")?.value || "",
                task: document.getElementById("starTask")?.value || "",
                action: document.getElementById("starAction")?.value || "",
                result: document.getElementById("starResult")?.value || "",
            };

            const resp = await fetch("/api/star-stories", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showAlert("danger", data.message || "Could not save STAR story.");
                return;
            }

            form.reset();
            updateLiveMetricPreview();
            showAlert("success", `Saved STAR story "${data.story.title}".`);
            await refreshStories();
        });
    }

    if (filterCompSelect) filterCompSelect.addEventListener("change", refreshStories);
    if (filterMissingChk) filterMissingChk.addEventListener("change", refreshStories);

    if (storiesContainer) {
        storiesContainer.addEventListener("click", async (e) => {
            const delBtn = e.target.closest(".btn-delete-star");
            if (!delBtn) return;

            const storyId = delBtn.dataset.id;
            const resp = await fetch(`/api/star-stories/${encodeURIComponent(storyId)}`, {
                method: "DELETE",
                headers: {
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
            });
            if (resp.ok) {
                showAlert("info", "STAR story deleted.");
                await refreshStories();
            }
        });
    }

    if (restoreInput) {
        restoreInput.addEventListener("change", async () => {
            const file = restoreInput.files && restoreInput.files[0];
            if (!file) return;

            const formData = new FormData();
            formData.append("file", file);

            const resp = await fetch("/api/star-stories/import", {
                method: "POST",
                headers: {
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: formData,
            });
            const data = await resp.json();
            restoreInput.value = "";

            if (!resp.ok || !data.success) {
                showAlert("danger", data.message || "JSON restore failed.");
                return;
            }

            showAlert("success", `Restored ${data.imported_count} STAR stor(ies) from JSON backup.`);
            await refreshStories();
        });
    }
});
