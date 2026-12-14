document.addEventListener("DOMContentLoaded", () => {
    const addForm = document.getElementById("addCustomMilestoneForm");
    const phasesContainer = document.getElementById("onboardingPhasesContainer");
    const alertBanner = document.getElementById("onboardingAlertBanner");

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

    function renderRoadmap(roadmap) {
        if (!roadmap) return;
        const s = roadmap.summary;

        document.getElementById(
            "overallProgressLabel"
        ).textContent = `${s.completed_milestones} / ${s.total_milestones} (${s.overall_progress_pct}%)`;
        const bar = document.getElementById("overallProgressBar");
        if (bar) {
            bar.style.width = `${s.overall_progress_pct}%`;
            bar.setAttribute("aria-valuenow", String(s.overall_progress_pct));
        }

        const phaseCardsRow = document.getElementById("phaseProgressCardsRow");
        if (phaseCardsRow) {
            phaseCardsRow.innerHTML = (roadmap.phases || [])
                .map(
                    (ph) => `
          <div class="col-md-4">
            <div class="border rounded p-2 bg-body-tertiary">
              <div class="d-flex justify-content-between small fw-bold mb-1">
                <span>${escapeHtml(ph.label)}</span>
                <span class="font-monospace">${ph.completed_count}/${ph.total_count} (${ph.progress_pct}%)</span>
              </div>
              <div class="progress" style="height: 8px;">
                <div class="progress-bar bg-primary" style="width: ${ph.progress_pct}%;"></div>
              </div>
            </div>
          </div>`
                )
                .join("");
        }

        if (phasesContainer) {
            phasesContainer.innerHTML = (roadmap.phases || [])
                .map((ph) => {
                    const itemsHtml = (ph.milestones || [])
                        .map(
                            (m) => `
              <div class="border rounded p-3 bg-body-tertiary">
                <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                  <div class="form-check">
                    <input
                      class="form-check-input onboarding-complete-checkbox"
                      type="checkbox"
                      id="m-${escapeHtml(m.id)}"
                      data-id="${escapeHtml(m.id)}"
                      ${m.completed ? "checked" : ""}>
                    <label class="form-check-label fw-semibold ${m.completed ? "text-decoration-line-through text-muted" : ""
                                }" for="m-${escapeHtml(m.id)}">
                      ${escapeHtml(m.title)}
                      ${m.is_custom ? '<span class="badge bg-info text-dark ms-1">Custom</span>' : ""}
                    </label>
                    ${m.deliverable_hint
                                    ? `<div class="small text-muted mt-1">${escapeHtml(m.deliverable_hint)}</div>`
                                    : ""
                                }
                  </div>
                  <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2 btn-delete-milestone" data-id="${escapeHtml(
                                    m.id
                                )}">Remove</button>
                </div>
                <div class="input-group input-group-sm">
                  <span class="input-group-text">1:1 Brag-Doc Evidence</span>
                  <input
                    type="text"
                    class="form-control onboarding-impact-input"
                    data-id="${escapeHtml(m.id)}"
                    value="${escapeHtml(m.impact_note)}"
                    placeholder="Log PR #, latency reduction, or mentor feedback for your 1:1 review...">
                  <button type="button" class="btn btn-outline-secondary btn-save-impact-note" data-id="${escapeHtml(
                                    m.id
                                )}">Save Note</button>
                </div>
              </div>`
                        )
                        .join("");

                    return `
            <section class="card shadow-sm">
              <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
                <div>
                  <h2 class="h5 mb-0">${escapeHtml(ph.label)}</h2>
                  <small class="text-muted">${escapeHtml(ph.focus)}</small>
                </div>
                <span class="badge bg-secondary font-monospace">${ph.completed_count} / ${ph.total_count} Done</span>
              </div>
              <div class="card-body vstack gap-3">${itemsHtml}</div>
            </section>`;
                })
                .join("");
        }
    }

    if (addForm) {
        addForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(addForm);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/onboarding-roadmap/milestones", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not add custom milestone.");
                return;
            }

            addForm.reset();
            showBanner("success", `Added custom milestone: ${data.milestone.title}`);
            renderRoadmap(data.roadmap);
        });
    }

    if (phasesContainer) {
        phasesContainer.addEventListener("change", async (e) => {
            const cb = e.target.closest(".onboarding-complete-checkbox");
            if (!cb) return;
            const mid = cb.dataset.id;

            const resp = await fetch(`/api/onboarding-roadmap/milestones/${encodeURIComponent(mid)}`, {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ completed: cb.checked }),
            });
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderRoadmap(data.roadmap);
            }
        });

        phasesContainer.addEventListener("click", async (e) => {
            const saveNoteBtn = e.target.closest(".btn-save-impact-note");
            if (saveNoteBtn) {
                const mid = saveNoteBtn.dataset.id;
                const inputEl = phasesContainer.querySelector(`.onboarding-impact-input[data-id="${mid}"]`);
                const impact_note = inputEl ? inputEl.value : "";

                const resp = await fetch(`/api/onboarding-roadmap/milestones/${encodeURIComponent(mid)}`, {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify({ impact_note }),
                });
                const data = await resp.json();
                if (resp.ok && data.success) {
                    showBanner("success", "Saved 1:1 brag-doc impact note.");
                    renderRoadmap(data.roadmap);
                }
                return;
            }

            const delBtn = e.target.closest(".btn-delete-milestone");
            if (delBtn) {
                const mid = delBtn.dataset.id;
                const resp = await fetch(`/api/onboarding-roadmap/milestones/${encodeURIComponent(mid)}`, {
                    method: "DELETE",
                    headers: {
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                });
                const data = await resp.json();
                if (resp.ok && data.success) {
                    showBanner("info", "Milestone removed.");
                    renderRoadmap(data.roadmap);
                }
            }
        });
    }
});
