document.addEventListener("DOMContentLoaded", () => {
    const initialDataEl = document.getElementById("initialClashAnalysisData");
    const stagesDataEl = document.getElementById("clashStageLabelsData");
    let latestAnalysis = initialDataEl ? JSON.parse(initialDataEl.textContent) : null;
    const stageLabels = stagesDataEl ? JSON.parse(stagesDataEl.textContent) : {};

    const slotsContainer = document.getElementById("driveSlotsContainer");
    const addSlotBtn = document.getElementById("btnAddDriveEventRow");
    const runBtn = document.getElementById("btnRunClashDetection");
    const exportBtn = document.getElementById("btnExportClashPlanMd");
    const alertBanner = document.getElementById("clashAlertBanner");
    const timelineContainer = document.getElementById("visualTimelineContainer");
    const conflictsContainer = document.getElementById("conflictAlertsContainer");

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

    function collectDriveEvents() {
        return Array.from(document.querySelectorAll(".drive-slot-row")).map((row, idx) => ({
            event_id: `drv-${idx + 1}`,
            company: row.querySelector(".slot-company")?.value.trim() || "",
            round_name: row.querySelector(".slot-round")?.value.trim() || "Placement Round",
            stage: row.querySelector(".slot-stage")?.value || "technical_interview",
            drive_date: row.querySelector(".slot-date")?.value || "",
            start_time: row.querySelector(".slot-start")?.value || "",
            end_time: row.querySelector(".slot-end")?.value || "",
            priority_tier: parseInt(row.querySelector(".slot-tier")?.value || "2", 10),
        }));
    }

    function renderAnalysis(data) {
        if (!data) return;
        latestAnalysis = data;

        if (data.countdown) {
            document.getElementById("cdDaysRemaining").textContent = `${data.countdown.days_remaining}d`;
            document.getElementById("cdNextDriveLabel").textContent = `${data.countdown.next_company} (${data.countdown.next_date} at ${data.countdown.next_start_time})`;
        }
        if (data.summary) {
            document.getElementById("statExactCollisions").textContent = String(data.summary.exact_collisions);
            document.getElementById("statTightTransitions").textContent = String(data.summary.tight_transitions);
        }

        // 1. Render Visual Timeline Tracks
        if (timelineContainer) {
            const days = data.daily_timelines || [];
            timelineContainer.innerHTML = days
                .map((day) => {
                    const tracksHtml = (day.events || [])
                        .map((ev) => {
                            const barClass = `bar-${ev.status}`;
                            const titleText = `${ev.company} — ${ev.round_name} (${ev.start_time}–${ev.end_time})`;
                            return `
                <div class="timeline-track mb-2">
                  <div
                    class="timeline-bar ${barClass}"
                    style="left: ${ev.timeline_left_pct}%; width: ${ev.timeline_width_pct}%;"
                    title="${escapeHtml(titleText)}">
                    ${escapeHtml(ev.company)} (${escapeHtml(ev.start_time)}–${escapeHtml(ev.end_time)})
                  </div>
                </div>`;
                        })
                        .join("");

                    return `
            <div class="border rounded p-3">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <strong class="small">${escapeHtml(day.day_label)}</strong>
                ${day.has_conflict
                            ? '<span class="badge bg-danger">Attention Needed</span>'
                            : '<span class="badge bg-success">No Clashes</span>'
                        }
              </div>
              ${tracksHtml}
            </div>`;
                })
                .join("");
        }

        // 2. Render Conflict Alerts & Priority Resolution Steps
        if (conflictsContainer) {
            const conflicts = data.conflicts || [];
            if (!conflicts.length) {
                conflictsContainer.innerHTML = `
          <div class="alert alert-success mb-0">
            All scheduled company drives are conflict-free with at least ${data.buffer_threshold_minutes} minutes of transition buffer!
          </div>`;
                return;
            }

            conflictsContainer.innerHTML = conflicts
                .map((c) => {
                    const isHigh = c.severity === "high";
                    const cardBorder = isHigh ? "border-danger" : "border-warning";
                    const badgeClass = isHigh ? "bg-danger" : "bg-warning text-dark";
                    const stepsHtml = ((c.resolution && c.resolution.steps) || [])
                        .map((st) => `<li>${escapeHtml(st.replace(/\*\*/g, ""))}</li>`)
                        .join("");

                    return `
            <article class="card ${cardBorder}">
              <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
                <span class="fw-bold small">${escapeHtml(c.summary)}</span>
                <span class="badge ${badgeClass}">${escapeHtml(c.type_label)}</span>
              </div>
              <div class="card-body small">
                <div class="fw-semibold text-primary mb-1">Recommended Priority Resolution Steps:</div>
                <ol class="mb-0 ps-3">${stepsHtml}</ol>
              </div>
            </article>`;
                })
                .join("");
        }
    }

    async function detectClashes() {
        const events = collectDriveEvents();
        const resp = await fetch("/api/drives/detect-clashes", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify({ events }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Could not analyze drive schedule.");
            return;
        }

        if (alertBanner) alertBanner.classList.add("d-none");
        renderAnalysis(data);
    }

    if (addSlotBtn && slotsContainer) {
        addSlotBtn.addEventListener("click", () => {
            const firstDate = document.querySelector(".slot-date")?.value || "";
            const stageOptions = Object.entries(stageLabels)
                .map(([code, lbl]) => `<option value="${escapeHtml(code)}">${escapeHtml(lbl)}</option>`)
                .join("");

            const row = document.createElement("div");
            row.className = "row g-2 align-items-end border rounded p-2 drive-slot-row";
            row.innerHTML = `
        <div class="col-md-2">
          <label class="form-label small fw-semibold mb-1">Company</label>
          <input type="text" class="form-control form-control-sm slot-company" placeholder="e.g., Flipkart" required>
        </div>
        <div class="col-md-2">
          <label class="form-label small fw-semibold mb-1">Round</label>
          <input type="text" class="form-control form-control-sm slot-round" value="Technical Round">
        </div>
        <div class="col-md-2">
          <label class="form-label small fw-semibold mb-1">Stage</label>
          <select class="form-select form-select-sm slot-stage">${stageOptions}</select>
        </div>
        <div class="col-md-2">
          <label class="form-label small fw-semibold mb-1">Date</label>
          <input type="date" class="form-control form-control-sm slot-date" value="${escapeHtml(firstDate)}" required>
        </div>
        <div class="col-md-1">
          <label class="form-label small fw-semibold mb-1">Start</label>
          <input type="time" class="form-control form-control-sm slot-start" value="15:00" required>
        </div>
        <div class="col-md-1">
          <label class="form-label small fw-semibold mb-1">End</label>
          <input type="time" class="form-control form-control-sm slot-end" value="16:00" required>
        </div>
        <div class="col-md-1">
          <label class="form-label small fw-semibold mb-1">Tier</label>
          <select class="form-select form-select-sm slot-tier" aria-label="Priority tier">
            <option value="1">T1</option>
            <option value="2" selected>T2</option>
            <option value="3">T3</option>
          </select>
        </div>
        <div class="col-md-1 d-grid">
          <button type="button" class="btn btn-outline-danger btn-sm btn-remove-slot" aria-label="Remove slot">×</button>
        </div>`;
            slotsContainer.appendChild(row);
        });

        slotsContainer.addEventListener("click", (e) => {
            const remBtn = e.target.closest(".btn-remove-slot");
            if (!remBtn) return;
            const rows = document.querySelectorAll(".drive-slot-row");
            if (rows.length > 1) {
                remBtn.closest(".drive-slot-row")?.remove();
            }
        });
    }

    if (runBtn) {
        runBtn.addEventListener("click", detectClashes);
    }

    if (exportBtn) {
        exportBtn.addEventListener("click", async () => {
            const events = collectDriveEvents();
            const resp = await fetch("/api/drives/export-plan.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ events }),
            });

            if (!resp.ok) {
                const err = await resp.json().catch(() => ({}));
                showBanner("danger", err.message || "Could not export resolution plan.");
                return;
            }

            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "drive_clash_resolution_plan.md";
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }

    if (latestAnalysis) {
        renderAnalysis(latestAnalysis);
    }
});
