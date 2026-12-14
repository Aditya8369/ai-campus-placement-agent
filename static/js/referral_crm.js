document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("referralCrmForm");
    const tableBody = document.getElementById("referralTableBody");
    const statusFilterSelect = document.getElementById("filterReferralStatus");
    const dueOnlyCheckbox = document.getElementById("filterFollowUpDueOnly");
    const searchInput = document.getElementById("searchReferralInput");
    const importInput = document.getElementById("inputImportReferralsJson");
    const alertBanner = document.getElementById("referralAlertBanner");

    const STATUS_OPTIONS = [
        ["drafted", "Drafted"],
        ["sent", "Sent"],
        ["follow_up_due", "Follow-Up Due"],
        ["referred", "Referred"],
        ["no_response", "No Response"],
    ];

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

    function renderReferrals(items) {
        if (!tableBody) return;

        const totalEl = document.getElementById("statTotalReferrals");
        const dueEl = document.getElementById("statFollowUpDue");
        const refEl = document.getElementById("statReferredCount");

        if (totalEl) totalEl.textContent = String(items.length);
        if (dueEl) {
            dueEl.textContent = String(items.filter((i) => i.is_follow_up_due).length);
        }
        if (refEl) {
            refEl.textContent = String(items.filter((i) => i.status === "referred").length);
        }

        if (!items.length) {
            tableBody.innerHTML = `
        <tr>
          <td colspan="7" class="text-center text-muted py-4">
            No referral outreach records match the current filter.
          </td>
        </tr>`;
            return;
        }

        tableBody.innerHTML = items
            .map((item) => {
                const rowClass = item.is_follow_up_due
                    ? "table-warning"
                    : item.status === "referred"
                        ? "table-success"
                        : "";

                let alertBadge = "";
                if (item.is_follow_up_due) {
                    alertBadge = `<span class="badge bg-warning text-dark">${escapeHtml(item.alert_message)}</span>`;
                } else if (item.alert_message) {
                    alertBadge = `<small class="text-muted">${escapeHtml(item.alert_message)}</small>`;
                }

                const optionsHtml = STATUS_OPTIONS.map(
                    ([code, label]) =>
                        `<option value="${code}" ${item.effective_status === code ? "selected" : ""}>${label}</option>`
                ).join("");

                return `
          <tr data-id="${escapeHtml(item.id)}" class="${rowClass}">
            <td class="fw-semibold">${escapeHtml(item.referrer_name)}</td>
            <td>
              <div>${escapeHtml(item.company)}</div>
              <small class="text-muted">${escapeHtml(item.role)}</small>
            </td>
            <td class="font-monospace small">${escapeHtml(item.job_id || "—")}</td>
            <td>
              <div>${escapeHtml(item.outreach_date || "Not sent")}</div>
              ${alertBadge}
            </td>
            <td>
              <select
                class="form-select form-select-sm inline-referral-status"
                aria-label="Status for ${escapeHtml(item.referrer_name)} at ${escapeHtml(item.company)}"
                data-id="${escapeHtml(item.id)}">
                ${optionsHtml}
              </select>
            </td>
            <td class="small text-muted" style="max-width: 220px;">${escapeHtml(item.notes || "—")}</td>
            <td class="text-end">
              <button
                type="button"
                class="btn btn-outline-danger btn-sm btn-delete-referral"
                data-id="${escapeHtml(item.id)}"
                aria-label="Delete referral ${escapeHtml(item.referrer_name)}">
                Delete
              </button>
            </td>
          </tr>`;
            })
            .join("");
    }

    async function refreshReferrals() {
        const params = new URLSearchParams({
            status: statusFilterSelect ? statusFilterSelect.value : "all",
            follow_up_due: dueOnlyCheckbox && dueOnlyCheckbox.checked ? "true" : "false",
            q: searchInput ? searchInput.value.trim() : "",
        });
        const resp = await fetch(`/api/referrals?${params.toString()}`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            renderReferrals(data.referrals);
        }
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(form);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/referrals", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not add referral record.");
                return;
            }

            form.reset();
            showBanner("success", `Logged referral outreach to ${data.referral.referrer_name} (${data.referral.company}).`);
            await refreshReferrals();
        });
    }

    if (statusFilterSelect) statusFilterSelect.addEventListener("change", refreshReferrals);
    if (dueOnlyCheckbox) dueOnlyCheckbox.addEventListener("change", refreshReferrals);
    if (searchInput) searchInput.addEventListener("input", refreshReferrals);

    if (tableBody) {
        tableBody.addEventListener("change", async (e) => {
            const sel = e.target.closest(".inline-referral-status");
            if (!sel) return;

            const refId = sel.dataset.id;
            const resp = await fetch(`/api/referrals/${encodeURIComponent(refId)}`, {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ status: sel.value }),
            });
            if (resp.ok) {
                await refreshReferrals();
            }
        });

        tableBody.addEventListener("click", async (e) => {
            const delBtn = e.target.closest(".btn-delete-referral");
            if (!delBtn) return;

            const refId = delBtn.dataset.id;
            const resp = await fetch(`/api/referrals/${encodeURIComponent(refId)}`, {
                method: "DELETE",
                headers: {
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
            });
            if (resp.ok) {
                showBanner("info", "Referral record deleted.");
                await refreshReferrals();
            }
        });
    }

    if (importInput) {
        importInput.addEventListener("change", async () => {
            const file = importInput.files && importInput.files[0];
            if (!file) return;

            const formData = new FormData();
            formData.append("file", file);

            const resp = await fetch("/api/referrals/import", {
                method: "POST",
                headers: {
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: formData,
            });
            const data = await resp.json();
            importInput.value = "";

            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "JSON import failed.");
                return;
            }

            showBanner("success", `Imported ${data.imported_count} referral record(s).`);
            await refreshReferrals();
        });
    }
});
