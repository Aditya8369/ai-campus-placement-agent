document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("studyPlannerConfigForm");
    const gridContainer = document.getElementById("weeklyTimetableGrid");
    const alertBanner = document.getElementById("plannerAlertBanner");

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

    function renderTimetable(tt) {
        if (!tt || !gridContainer) return;
        const s = tt.summary;
        document.getElementById("statPlannerBlocks").textContent = `${s.total_blocks} Blocks (${s.total_hours} hrs)`;
        document.getElementById(
            "statPlannerCompleted"
        ).textContent = `${s.completed_blocks} / ${s.total_blocks} (${s.completion_pct}%)`;
        document.getElementById(
            "statPlannerSplit"
        ).textContent = `${s.track_hours?.dsa ?? 0}h / ${s.track_hours?.core_cs ?? 0}h`;

        gridContainer.innerHTML = (tt.days || [])
            .map((day) => {
                const blocksHtml = (day.blocks || []).length
                    ? day.blocks
                        .map(
                            (blk) => `
                <div class="form-check border rounded p-2 ps-4 bg-body-tertiary">
                  <input
                    class="form-check-input study-block-checkbox"
                    type="checkbox"
                    id="blk-${escapeHtml(blk.id)}"
                    data-id="${escapeHtml(blk.id)}"
                    ${blk.completed ? "checked" : ""}>
                  <label class="form-check-label small ${blk.completed ? "text-decoration-line-through text-muted" : ""
                                }" for="blk-${escapeHtml(blk.id)}">
                    <span class="font-monospace fw-bold text-primary d-block">${escapeHtml(
                                    blk.start_time
                                )}–${escapeHtml(blk.end_time)} (${blk.duration_minutes}m)</span>
                    <span class="badge bg-light text-dark border mb-1">${escapeHtml(blk.track_label)}</span>
                    <span class="d-block">${escapeHtml(blk.topic_title)}</span>
                  </label>
                </div>`
                        )
                        .join("")
                    : '<p class="small text-muted mb-0">No blocks scheduled.</p>';

                return `
          <div class="col-md-6 col-lg-4">
            <article class="card shadow-sm h-100 ${day.is_weekend ? "border-primary" : ""}">
              <div class="card-header d-flex justify-content-between align-items-center">
                <strong>${escapeHtml(day.day_name)}</strong>
                <span class="badge bg-secondary font-monospace">${day.total_minutes}m</span>
              </div>
              <div class="card-body vstack gap-2">${blocksHtml}</div>
            </article>
          </div>`;
            })
            .join("");
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(form);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/study-planner/generate", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not generate weekly study plan.");
                return;
            }

            showBanner("success", "Generated focused weekly study timetable.");
            renderTimetable(data.timetable);
        });
    }

    if (gridContainer) {
        gridContainer.addEventListener("change", async (e) => {
            const cb = e.target.closest(".study-block-checkbox");
            if (!cb) return;
            const bid = cb.dataset.id;

            const resp = await fetch(`/api/study-planner/blocks/${encodeURIComponent(bid)}`, {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ completed: cb.checked }),
            });
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderTimetable(data.timetable);
            }
        });
    }
});
