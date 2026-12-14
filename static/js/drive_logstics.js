document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("driveLogisticsForm");
    const alertBanner = document.getElementById("logisticsAlertBanner");
    const checklistContainer = document.getElementById("packingChecklistContainer");
    const packingBadge = document.getElementById("packingProgressBadge");
    const savedPlansList = document.getElementById("savedLogisticsPlansList");
    const savedCountBadge = document.getElementById("savedLogisticsCount");
    const exportCurrentBtn = document.getElementById("btnDownloadCurrentItineraryMd");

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

    function format12Hour(dateObj, baseDateStr) {
        const pad = (n) => String(n).padStart(2, "0");
        const ymd = `${dateObj.getFullYear()}-${pad(dateObj.getMonth() + 1)}-${pad(dateObj.getDate())}`;
        const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
        const prefix = baseDateStr && ymd < baseDateStr ? `${pad(dateObj.getDate())} ${months[dateObj.getMonth()]} ` : "";
        let hours = dateObj.getHours();
        const mins = pad(dateObj.getMinutes());
        const ampm = hours >= 12 ? "PM" : "AM";
        hours = hours % 12 || 12;
        return `${prefix}${pad(hours)}:${mins} ${ampm}`;
    }

    function recalculateTimesLocally() {
        const dateStr = document.getElementById("logiDate")?.value || "2026-12-10";
        const timeStr = document.getElementById("logiReportingTime")?.value || "08:30";
        const commute = parseInt(document.getElementById("logiCommuteMins")?.value || "45", 10) || 0;
        const buffer = parseInt(document.getElementById("logiBufferMins")?.value || "30", 10) || 0;
        const prep = parseInt(document.getElementById("logiPrepMins")?.value || "60", 10) || 60;

        const [y, m, d] = dateStr.split("-").map(Number);
        const [hh, mm] = timeStr.split(":").map(Number);
        if (!y || Number.isNaN(hh)) return;

        const reportDt = new Date(y, m - 1, d, hh, mm, 0);
        const gateDt = new Date(reportDt.getTime() - 15 * 60000);
        const departDt = new Date(reportDt.getTime() - (commute + buffer) * 60000);
        const wakeDt = new Date(departDt.getTime() - prep * 60000);

        document.getElementById("dispReportingTime").textContent = format12Hour(reportDt, dateStr);
        document.getElementById("dispGateArrivalTime").textContent = format12Hour(gateDt, dateStr);
        document.getElementById("dispDepartureTime").textContent = format12Hour(departDt, dateStr);
        document.getElementById("dispWakeUpTime").textContent = format12Hour(wakeDt, dateStr);
    }

    function updatePackingCounter() {
        const all = document.querySelectorAll(".packing-item-checkbox");
        const checked = document.querySelectorAll(".packing-item-checkbox:checked");
        if (packingBadge) {
            packingBadge.textContent = `${checked.length} / ${all.length} Packed`;
            packingBadge.className =
                all.length > 0 && checked.length === all.length
                    ? "badge bg-success"
                    : "badge bg-secondary";
        }
    }

    function collectPayload() {
        const checklist = Array.from(document.querySelectorAll(".packing-item-checkbox")).map((cb) => ({
            id: cb.dataset.itemId,
            checked: cb.checked,
        }));

        return {
            company_name: document.getElementById("logiCompany")?.value || "",
            drive_mode: document.getElementById("logiDriveMode")?.value || "pool_campus",
            venue_name: document.getElementById("logiVenue")?.value || "",
            venue_address: document.getElementById("logiAddress")?.value || "",
            transport_mode: document.getElementById("logiTransport")?.value || "",
            drive_date: document.getElementById("logiDate")?.value || "",
            reporting_time: document.getElementById("logiReportingTime")?.value || "08:30",
            commute_minutes: parseInt(document.getElementById("logiCommuteMins")?.value || "45", 10),
            buffer_minutes: parseInt(document.getElementById("logiBufferMins")?.value || "30", 10),
            morning_prep_minutes: parseInt(document.getElementById("logiPrepMins")?.value || "60", 10),
            dress_code: document.getElementById("logiDressCode")?.value || "business_formal",
            notes: document.getElementById("logiNotes")?.value || "",
            checklist,
        };
    }

    async function refreshSavedPlans() {
        const resp = await fetch("/api/drive-logistics/plans");
        const data = await resp.json();
        if (!resp.ok || !data.success || !savedPlansList) return;

        if (savedCountBadge) savedCountBadge.textContent = String(data.count);
        const plans = data.plans || [];
        if (!plans.length) {
            savedPlansList.innerHTML = '<p class="small text-muted mb-0">No saved drive itineraries yet.</p>';
            return;
        }

        savedPlansList.innerHTML = plans
            .map(
                (p) => `
        <div class="border rounded p-2 d-flex justify-content-between align-items-center gap-2" data-plan-id="${escapeHtml(p.id)}">
          <div class="small">
            <div class="fw-bold">${escapeHtml(p.company_name)} — ${escapeHtml(p.drive_date)}</div>
            <div class="text-muted">
              Wake-up: <strong>${escapeHtml(p.timeline.wake_up_display)}</strong> • Leave: <strong>${escapeHtml(p.timeline.departure_display)}</strong> • Report: ${escapeHtml(p.timeline.reporting_display)}
            </div>
          </div>
          <div class="d-flex gap-1">
            <a href="/api/drive-logistics/plans/${encodeURIComponent(p.id)}/export.md" class="btn btn-outline-primary btn-sm py-0 px-2">.md</a>
            <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2 btn-delete-logistics" data-id="${escapeHtml(p.id)}">×</button>
          </div>
        </div>`
            )
            .join("");
    }

    document.querySelectorAll(".logi-input").forEach((el) => {
        el.addEventListener("input", recalculateTimesLocally);
        el.addEventListener("change", recalculateTimesLocally);
    });

    if (checklistContainer) {
        checklistContainer.addEventListener("change", updatePackingCounter);
    }

    if (exportCurrentBtn) {
        exportCurrentBtn.addEventListener("click", async () => {
            const payload = collectPayload();
            const resp = await fetch("/api/drive-logistics/preview", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Enter Company Name and Venue before exporting itinerary.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            const blob = new Blob([data.plan.markdown_itinerary], { type: "text/markdown" });
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            const slug = (payload.company_name || "Campus_Drive").replace(/[^A-Za-z0-9_-]+/g, "_");
            a.href = url;
            a.download = `${slug}_Drive_Itinerary.md`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const payload = collectPayload();
            const resp = await fetch("/api/drive-logistics/plans", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not save drive logistics plan.");
                return;
            }

            showBanner("success", `Saved drive logistics itinerary for ${data.plan.company_name}.`);
            await refreshSavedPlans();
        });
    }

    if (savedPlansList) {
        savedPlansList.addEventListener("click", async (e) => {
            const delBtn = e.target.closest(".btn-delete-logistics");
            if (!delBtn) return;
            const pid = delBtn.dataset.id;
            const resp = await fetch(`/api/drive-logistics/plans/${encodeURIComponent(pid)}`, {
                method: "DELETE",
                headers: {
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
            });
            if (resp.ok) {
                showBanner("info", "Saved drive itinerary deleted.");
                await refreshSavedPlans();
            }
        });
    }

    recalculateTimesLocally();
    updatePackingCounter();
});
