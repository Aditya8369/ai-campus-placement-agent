document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("starStoryForm");
    const formHeading = document.getElementById("starFormHeading");
    const editingIdInput = document.getElementById("editingStarStoryId");
    const cancelEditBtn = document.getElementById("btnCancelEditStar");
    const saveBtn = document.getElementById("btnSaveStarStory");
    const filterSelect = document.getElementById("filterStarCompetency");
    const listContainer = document.getElementById("starStoriesListContainer");
    const countBadge = document.getElementById("starStoriesCountBadge");
    const alertBanner = document.getElementById("starAlertBanner");
    const printBtn = document.getElementById("btnPrintStarCribSheet");
    const exportLink = document.getElementById("btnExportStarCribSheetMd");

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

    function countWords(txt) {
        return (txt || "").trim().split(/\s+/).filter(Boolean).length;
    }

    function updateLiveBalanceBar() {
        const wS = countWords(document.getElementById("starSituationText")?.value);
        const wT = countWords(document.getElementById("starTaskText")?.value);
        const wA = countWords(document.getElementById("starActionText")?.value);
        const wR = countWords(document.getElementById("starResultText")?.value);
        const total = wS + wT + wA + wR;

        document.getElementById("cntWordsS").textContent = `${wS}w`;
        document.getElementById("cntWordsT").textContent = `${wT}w`;
        document.getElementById("cntWordsA").textContent = `${wA}w`;
        document.getElementById("cntWordsR").textContent = `${wR}w`;

        const estSec = total > 0 ? Math.max(20, Math.round((total / 145) * 60)) : 0;
        document.getElementById("liveStarTotalWordsBadge").textContent = `${total} words (~${estSec}s)`;

        const pct = (n) => (total > 0 ? ((n / total) * 100).toFixed(1) : "0.0");
        const pS = pct(wS);
        const pT = pct(wT);
        const pA = pct(wA);
        const pR = pct(wR);

        document.getElementById("liveStarRatioSummary").textContent = `S: ${pS}% | T: ${pT}% | A: ${pA}% | R: ${pR}%`;
        document.getElementById("barShareS").style.width = `${pS}%`;
        document.getElementById("barShareT").style.width = `${pT}%`;
        document.getElementById("barShareA").style.width = `${pA}%`;
        document.getElementById("barShareR").style.width = `${pR}%`;

        const tipEl = document.getElementById("liveStarBalanceTip");
        if (!tipEl) return;
        if (total === 0) {
            tipEl.textContent = "Keep Situation + Task concise and dedicate ~45% of your story to the specific Actions you owned.";
        } else if (parseFloat(pS) + parseFloat(pT) > 42) {
            tipEl.textContent = "Tip: Background setup (S + T) exceeds 42% — tighten context so your Action stands out.";
        } else if (parseFloat(pA) < 35) {
            tipEl.textContent = "Tip: Expand the Action section (currently under 35%) with concrete technical steps you personally led.";
        } else if (parseFloat(pR) < 15) {
            tipEl.textContent = "Tip: Expand the Result section (currently under 15%) with quantified impact metrics.";
        } else {
            tipEl.textContent = "Great balance! Crisp setup, ownership-focused Action, and quantified Result.";
        }
    }

    function resetForm() {
        if (!form) return;
        form.reset();
        if (editingIdInput) editingIdInput.value = "";
        if (formHeading) formHeading.textContent = "1. Draft Behavioral STAR Story";
        if (saveBtn) saveBtn.textContent = "Save STAR Story";
        if (cancelEditBtn) cancelEditBtn.classList.add("d-none");
        updateLiveBalanceBar();
    }

    function loadStoryForEdit(story) {
        if (!story) return;
        if (editingIdInput) editingIdInput.value = story.id || "";
        document.getElementById("starTitleInput").value = story.title || "";
        document.getElementById("starProjectContextInput").value = story.project_context || "";
        document.getElementById("starSituationText").value = story.situation || "";
        document.getElementById("starTaskText").value = story.task || "";
        document.getElementById("starActionText").value = story.action || "";
        document.getElementById("starResultText").value = story.result || "";

        const selectedComps = new Set(story.competencies || []);
        document.querySelectorAll(".star-comp-checkbox").forEach((cb) => {
            cb.checked = selectedComps.has(cb.value);
        });

        if (formHeading) formHeading.textContent = `Editing STAR Story — ${story.title}`;
        if (saveBtn) saveBtn.textContent = "Update STAR Story";
        if (cancelEditBtn) cancelEditBtn.classList.remove("d-none");
        updateLiveBalanceBar();
        form.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function renderStories(stories) {
        if (!listContainer) return;
        if (countBadge) countBadge.textContent = String(stories.length);

        if (!stories.length) {
            listContainer.innerHTML =
                '<p class="text-center text-muted py-4 mb-0">No STAR stories match the selected competency filter.</p>';
            return;
        }

        listContainer.innerHTML = stories
            .map((story) => {
                const bal = story.balance;
                const badgeCls = bal.is_well_balanced ? "bg-success" : "bg-warning text-dark";
                const tagsHtml = (story.competency_labels || [])
                    .map((lbl) => `<span class="badge bg-light text-dark border">${escapeHtml(lbl)}</span>`)
                    .join(" ");
                const serialized = escapeHtml(JSON.stringify(story));

                return `
          <article class="border rounded p-3" data-story-id="${escapeHtml(story.id)}">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2 pb-2 border-bottom">
              <div>
                <h3 class="h6 fw-bold mb-1">${escapeHtml(story.title)}</h3>
                <div class="small text-muted mb-1">
                  ${story.project_context ? `${escapeHtml(story.project_context)} • ` : ""}
                  ${bal.total_words} words (~${bal.estimated_speaking_seconds}s) •
                  <span class="badge ${badgeCls}">Balance: ${bal.balance_score}/100</span>
                </div>
                <div class="d-flex flex-wrap gap-1">${tagsHtml}</div>
              </div>
              <div class="d-flex gap-2">
                <button type="button" class="btn btn-outline-secondary btn-sm btn-edit-star" data-story="${serialized}">Edit</button>
                <button type="button" class="btn btn-outline-danger btn-sm btn-delete-star" data-id="${escapeHtml(story.id)}">Delete</button>
              </div>
            </div>
            <div class="row g-2 small">
              <div class="col-md-6"><strong>S:</strong> ${escapeHtml(story.situation)}</div>
              <div class="col-md-6"><strong>T:</strong> ${escapeHtml(story.task)}</div>
              <div class="col-md-6"><strong>A:</strong> ${escapeHtml(story.action)}</div>
              <div class="col-md-6"><strong>R:</strong> ${escapeHtml(story.result)}</div>
            </div>
          </article>`;
            })
            .join("");
    }

    async function refreshStories() {
        const comp = filterSelect ? filterSelect.value : "all";
        if (exportLink) {
            exportLink.href = `/api/star-stories/export.md?competency=${encodeURIComponent(comp)}`;
        }
        const resp = await fetch(`/api/star-stories?competency=${encodeURIComponent(comp)}`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            renderStories(data.stories);
        }
    }

    document.querySelectorAll(".star-section-textarea").forEach((el) => {
        el.addEventListener("input", updateLiveBalanceBar);
    });

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const editId = editingIdInput ? editingIdInput.value.trim() : "";
            const competencies = Array.from(
                document.querySelectorAll(".star-comp-checkbox:checked")
            ).map((cb) => cb.value);

            const payload = {
                title: document.getElementById("starTitleInput")?.value || "",
                project_context: document.getElementById("starProjectContextInput")?.value || "",
                competencies,
                situation: document.getElementById("starSituationText")?.value || "",
                task: document.getElementById("starTaskText")?.value || "",
                action: document.getElementById("starActionText")?.value || "",
                result: document.getElementById("starResultText")?.value || "",
            };

            const url = editId
                ? `/api/star-stories/${encodeURIComponent(editId)}`
                : "/api/star-stories";
            const method = editId ? "PATCH" : "POST";

            const resp = await fetch(url, {
                method,
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not save STAR story.");
                return;
            }

            resetForm();
            showBanner("success", editId ? "Updated behavioral STAR story." : "Saved behavioral STAR story.");
            await refreshStories();
        });
    }

    if (cancelEditBtn) cancelEditBtn.addEventListener("click", resetForm);
    if (filterSelect) filterSelect.addEventListener("change", refreshStories);
    if (printBtn) printBtn.addEventListener("click", () => window.print());

    if (listContainer) {
        listContainer.addEventListener("click", async (e) => {
            const editBtn = e.target.closest(".btn-edit-star");
            if (editBtn) {
                try {
                    loadStoryForEdit(JSON.parse(editBtn.dataset.story || "{}"));
                } catch (err) {
                    showBanner("danger", "Could not load STAR story for editing.");
                }
                return;
            }

            const delBtn = e.target.closest(".btn-delete-star");
            if (delBtn) {
                const sid = delBtn.dataset.id;
                const resp = await fetch(`/api/star-stories/${encodeURIComponent(sid)}`, {
                    method: "DELETE",
                    headers: {
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                });
                if (resp.ok) {
                    showBanner("info", "STAR story deleted.");
                    await refreshStories();
                }
            }
        });
    }

    updateLiveBalanceBar();
});
