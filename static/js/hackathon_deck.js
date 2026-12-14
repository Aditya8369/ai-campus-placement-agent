document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("hackathonDeckForm");
    const alertBanner = document.getElementById("deckAlertBanner");
    const resultsSection = document.getElementById("deckResultsSection");
    const slidesGrid = document.getElementById("sixSlidesGridContainer");
    const qaContainer = document.getElementById("judgeQaContainer");
    const exportBtn = document.getElementById("btnExportDeckMarkdown");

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

    function renderDeck(deck) {
        if (!deck || !resultsSection || !slidesGrid) return;
        resultsSection.classList.remove("d-none");

        document.getElementById("deckSummaryHeading").textContent = `${deck.project_title} — 6-Slide Outline (${deck.duration_label})`;
        document.getElementById(
            "deckTotalBudgetBadge"
        ).textContent = `Total Script: ${deck.total_script_words} words (~${deck.total_time_budget_seconds}s)`;

        slidesGrid.innerHTML = (deck.slides || [])
            .map((sl) => {
                const bulletsHtml = (sl.on_slide_bullets || [])
                    .map((b) => `<li>${escapeHtml(b)}</li>`)
                    .join("");

                return `
          <div class="col-md-6">
            <article class="card shadow-sm h-100">
              <div class="card-header d-flex justify-content-between align-items-center gap-2">
                <strong class="small">Slide ${sl.slide_number}: ${escapeHtml(sl.title)}</strong>
                <span class="badge bg-success font-monospace">
                  ${sl.time_budget_seconds}s | ${sl.actual_words}/${sl.word_budget}w
                </span>
              </div>
              <div class="card-body d-flex flex-column justify-content-between gap-2">
                <div>
                  <div class="small text-muted mb-2">
                    <strong>Layout:</strong> ${escapeHtml(sl.visual_layout)}
                  </div>
                  <ul class="small mb-2 ps-3">${bulletsHtml}</ul>
                </div>
                <div class="p-2 rounded bg-body-tertiary border small">
                  <strong class="text-primary d-block mb-1">Speaker Script:</strong>
                  ${escapeHtml(sl.speaker_script)}
                </div>
              </div>
            </article>
          </div>`;
            })
            .join("");

        if (qaContainer) {
            qaContainer.innerHTML = (deck.judge_qa_prompts || [])
                .map(
                    (qa, idx) => `
          <div class="border rounded p-3 bg-body-tertiary small">
            <div class="fw-bold text-dark mb-1">
              Q${idx + 1}. <span class="badge bg-secondary me-1">${escapeHtml(qa.category)}</span> ${escapeHtml(
                        qa.question
                    )}
            </div>
            <div class="text-muted"><strong>Defense Strategy:</strong> ${escapeHtml(qa.suggested_angle)}</div>
          </div>`
                )
                .join("");
        }
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const resp = await fetch("/api/hackathon-deck/generate", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(collectPayload()),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not generate 6-slide pitch deck.");
                return;
            }
            if (alertBanner) alertBanner.classList.add("d-none");
            renderDeck(data.deck);
        });
    }

    if (exportBtn) {
        exportBtn.addEventListener("click", async () => {
            const payload = collectPayload();
            const resp = await fetch("/api/hackathon-deck/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            if (!resp.ok) {
                const err = await resp.json().catch(() => ({}));
                showBanner("danger", err.message || "Fill in required project fields before exporting.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            const slug = (payload.project_title || "Hackathon_Deck").replace(/[^A-Za-z0-9_-]+/g, "_");
            a.href = url;
            a.download = `${slug}_6Slide_Deck.md`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
