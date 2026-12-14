document.addEventListener("DOMContentLoaded", () => {
    const profileForm = document.getElementById("studentProfileEligForm");
    const addRuleForm = document.getElementById("addCompanyRuleForm");
    const tbody = document.getElementById("eligibilityResultsBody");
    const alertBanner = document.getElementById("eligAlertBanner");
    const exportJsonBtn = document.getElementById("btnExportEligibilityJson");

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
            branch: document.getElementById("profBranch")?.value || "CSE",
            cgpa: parseFloat(document.getElementById("profCgpa")?.value || "7.85"),
            tenth_pct: parseFloat(document.getElementById("profTenth")?.value || "84.0"),
            twelfth_pct: parseFloat(document.getElementById("profTwelfth")?.value || "79.0"),
            active_backlogs: parseInt(document.getElementById("profBacklogs")?.value || "0", 10),
        };
    }

    function renderReport(report) {
        if (!report || !tbody) return;
        const s = report.summary || {};
        document.getElementById("statEligibleDrives").textContent = String(s.eligible_drives ?? 0);
        document.getElementById("statIneligibleDrives").textContent = String(s.ineligible_drives ?? 0);
        document.getElementById("statEligibilityPct").textContent = `${s.eligibility_rate_pct ?? 0}%`;

        const rows = report.evaluations || [];
        tbody.innerHTML = rows
            .map((ev) => {
                const statusHtml = ev.is_eligible
                    ? `<span class="badge bg-success">Eligible (+${ev.cgpa_headroom} CGPA margin)</span>`
                    : `<div class="vstack gap-1">${(ev.shortfall_gaps || [])
                        .map((g) => `<span class="badge bg-danger text-start">${escapeHtml(g.shortfall_label)}</span>`)
                        .join("")}</div>`;

                return `
          <tr class="${ev.is_eligible ? "table-success" : ""}">
            <td>
              <div class="fw-bold">${escapeHtml(ev.company_name)}</div>
              <small class="text-muted">${escapeHtml(ev.role_title)} • Branches: ${escapeHtml(
                    (ev.allowed_branches || []).join(", ")
                )}</small>
            </td>
            <td class="fw-semibold">${ev.ctc_lpa} LPA</td>
            <td class="small font-monospace">
              ${ev.min_cgpa} CGPA / ${ev.min_tenth_pct}% / ${ev.min_twelfth_pct}% (Max Backlogs: ${ev.max_active_backlogs
                    })
            </td>
            <td>${statusHtml}</td>
            <td class="text-end">
              <button type="button" class="btn btn-outline-danger btn-sm btn-delete-elig-rule" data-id="${escapeHtml(
                        ev.rule_id
                    )}">Remove</button>
            </td>
          </tr>`;
            })
            .join("");
    }

    async function runEvaluation() {
        const resp = await fetch("/api/eligibility/evaluate", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(collectProfilePayload()),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Could not evaluate eligibility.");
            return;
        }
        if (alertBanner) alertBanner.classList.add("d-none");
        renderReport(data.report);
    }

    if (profileForm) {
        profileForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            await runEvaluation();
        });
    }

    if (addRuleForm) {
        addRuleForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(addRuleForm);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/eligibility/rules", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not add company rule.");
                return;
            }

            addRuleForm.reset();
            showBanner("success", `Added cutoff rule for ${data.rule.company_name}.`);
            await runEvaluation();
        });
    }

    if (tbody) {
        tbody.addEventListener("click", async (e) => {
            const delBtn = e.target.closest(".btn-delete-elig-rule");
            if (!delBtn) return;
            const rid = delBtn.dataset.id;
            const resp = await fetch(`/api/eligibility/rules/${encodeURIComponent(rid)}`, {
                method: "DELETE",
                headers: {
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
            });
            if (resp.ok) {
                await runEvaluation();
            }
        });
    }

    if (exportJsonBtn) {
        exportJsonBtn.addEventListener("click", async () => {
            const resp = await fetch("/api/eligibility/export.json", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(collectProfilePayload()),
            });
            if (!resp.ok) return;

            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "campus_eligibility_report.json";
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
