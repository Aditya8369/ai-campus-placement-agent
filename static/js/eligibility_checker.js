document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("eligibilityCheckerForm");
    const alertBanner = document.getElementById("eligibilityAlertBanner");
    const resultsSection = document.getElementById("eligibilityResultsSection");
    const tableBody = document.getElementById("eligibilityTableBody");
    const filterSelect = document.getElementById("eligStatusFilter");
    const exportCsvBtn = document.getElementById("btnExportShortlistCsv");
    const exportJsonBtn = document.getElementById("btnExportShortlistJson");

    let latestEvaluation = null;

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

    function collectProfilePayload() {
        return {
            cgpa: parseFloat(document.getElementById("eligCgpa")?.value || "0"),
            tenth_pct: parseFloat(document.getElementById("eligTenth")?.value || "0"),
            twelfth_pct: parseFloat(document.getElementById("eligTwelfth")?.value || "0"),
            branch: document.getElementById("eligBranch")?.value || "CSE",
            backlogs: parseInt(document.getElementById("eligBacklogs")?.value || "0", 10),
        };
    }

    function filterRows(results, filterKey) {
        if (!Array.isArray(results)) return [];
        if (filterKey === "all") return results;
        if (filterKey === "eligible_and_borderline") {
            return results.filter((r) => r.status === "eligible" || r.status === "borderline");
        }
        return results.filter((r) => r.status === filterKey);
    }

    function renderTable() {
        if (!latestEvaluation || !tableBody) return;
        const activeFilter = filterSelect ? filterSelect.value : "all";
        const rows = filterRows(latestEvaluation.results, activeFilter);

        if (!rows.length) {
            tableBody.innerHTML = `
        <tr>
          <td colspan="5" class="text-center text-muted py-4">
            No companies match the selected filter.
          </td>
        </tr>`;
            return;
        }

        tableBody.innerHTML = rows
            .map((item) => {
                const badgeClass =
                    item.status === "eligible"
                        ? "bg-success"
                        : item.status === "borderline"
                            ? "bg-warning text-dark"
                            : "bg-danger";
                const rowClass =
                    item.status === "borderline"
                        ? "table-warning"
                        : item.status === "ineligible"
                            ? "table-light"
                            : "";
                const c = item.criteria || {};
                const cutoffSummary = `${Number(c.min_cgpa).toFixed(2)} CGPA | ${c.min_tenth_pct}% | ${c.min_twelfth_pct}% | ≤${c.max_active_backlogs} backlog`;

                return `
          <tr class="${rowClass}">
            <td class="fw-semibold">${escapeHtml(item.company)}</td>
            <td>${escapeHtml(item.role_track)}</td>
            <td><span class="badge ${badgeClass}">${escapeHtml(item.status_label)}</span></td>
            <td class="small text-muted">${escapeHtml(cutoffSummary)}</td>
            <td class="small">${escapeHtml(item.reason_summary)}</td>
          </tr>`;
            })
            .join("");
    }

    async function runEvaluation() {
        const payload = collectProfilePayload();
        const resp = await fetch("/api/eligibility/evaluate", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(payload),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Could not evaluate eligibility.");
            return;
        }

        if (alertBanner) alertBanner.classList.add("d-none");
        latestEvaluation = data;

        document.getElementById("countEligible").textContent = String(data.counts.eligible);
        document.getElementById("countBorderline").textContent = String(data.counts.borderline);
        document.getElementById("countIneligible").textContent = String(data.counts.ineligible);

        if (resultsSection) resultsSection.classList.remove("d-none");
        renderTable();
    }

    async function downloadShortlist(format) {
        const payload = {
            ...collectProfilePayload(),
            filter: filterSelect ? filterSelect.value : "all",
            format,
        };

        const resp = await fetch("/api/eligibility/export", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(payload),
        });

        if (!resp.ok) {
            const err = await resp.json().catch(() => ({}));
            showBanner("danger", err.message || "Export failed.");
            return;
        }

        const blob = await resp.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `eligibility_shortlist_${payload.filter}.${format}`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            await runEvaluation();
        });
    }

    if (filterSelect) {
        filterSelect.addEventListener("change", renderTable);
    }

    if (exportCsvBtn) {
        exportCsvBtn.addEventListener("click", () => downloadShortlist("csv"));
    }

    if (exportJsonBtn) {
        exportJsonBtn.addEventListener("click", () => downloadShortlist("json"));
    }
});