document.addEventListener("DOMContentLoaded", () => {
    const customForm = document.getElementById("addCustomDocumentForm");
    const catFilter = document.getElementById("filterVaultCategory");
    const statusFilter = document.getElementById("filterVaultStatus");
    const tableBody = document.getElementById("documentVaultTableBody");
    const alertBanner = document.getElementById("vaultAlertBanner");
    const printBtn = document.getElementById("btnPrintDocumentChecklist");

    const STATUS_OPTIONS = [
        ["pending", "Pending"],
        ["ready", "Ready (In Folder / Scanned)"],
        ["verified", "Verified (Original + Copies Checked)"],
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

    function updateSummaryCounters(summary) {
        if (!summary) return;
        document.getElementById("statVaultReadinessPct").textContent = `${summary.readiness_pct ?? 0}%`;
        document.getElementById("statVaultVerified").textContent = String(summary.verified ?? 0);
        document.getElementById("statVaultReady").textContent = String(summary.ready ?? 0);
        document.getElementById("statVaultPending").textContent = String(summary.pending ?? 0);
    }

    function renderVaultRows(items) {
        if (!tableBody) return;
        if (!items.length) {
            tableBody.innerHTML = `
        <tr>
          <td colspan="4" class="text-center text-muted py-4">
            No documents match the selected category or verification status.
          </td>
        </tr>`;
            return;
        }

        tableBody.innerHTML = items
            .map((doc) => {
                const rowCls =
                    doc.status === "verified"
                        ? "table-success"
                        : doc.status === "ready"
                            ? "table-info"
                            : "";
                const optsHtml = STATUS_OPTIONS.map(
                    ([code, lbl]) =>
                        `<option value="${code}" ${doc.status === code ? "selected" : ""}>${lbl}</option>`
                ).join("");

                return `
          <tr data-item-id="${escapeHtml(doc.id)}" class="${rowCls}">
            <td>
              <div class="fw-semibold">${escapeHtml(doc.title)}</div>
              ${doc.requirement_note
                        ? `<small class="text-muted">${escapeHtml(doc.requirement_note)}</small>`
                        : ""
                    }
            </td>
            <td><span class="badge bg-light text-dark border">${escapeHtml(doc.category_label)}</span></td>
            <td>
              <select
                class="form-select form-select-sm vault-status-select"
                aria-label="Status for ${escapeHtml(doc.title)}"
                data-id="${escapeHtml(doc.id)}">
                ${optsHtml}
              </select>
            </td>
            <td class="text-end">
              <button
                type="button"
                class="btn btn-outline-danger btn-sm btn-delete-vault-doc"
                data-id="${escapeHtml(doc.id)}"
                aria-label="Remove ${escapeHtml(doc.title)}">
                Remove
              </button>
            </td>
          </tr>`;
            })
            .join("");
    }

    async function refreshVault() {
        const params = new URLSearchParams({
            category: catFilter ? catFilter.value : "all",
            status: statusFilter ? statusFilter.value : "all",
        });
        const resp = await fetch(`/api/document-vault/items?${params.toString()}`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            updateSummaryCounters(data.summary);
            renderVaultRows(data.items);
        }
    }

    if (customForm) {
        customForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(customForm);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/document-vault/items", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not add custom document.");
                return;
            }

            customForm.reset();
            showBanner("success", `Added "${data.item.title}" to your document checklist.`);
            await refreshVault();
        });
    }

    if (catFilter) catFilter.addEventListener("change", refreshVault);
    if (statusFilter) statusFilter.addEventListener("change", refreshVault);

    if (tableBody) {
        tableBody.addEventListener("change", async (e) => {
            const sel = e.target.closest(".vault-status-select");
            if (!sel) return;
            const docId = sel.dataset.id;

            const resp = await fetch(`/api/document-vault/items/${encodeURIComponent(docId)}`, {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ status: sel.value }),
            });
            if (resp.ok) {
                await refreshVault();
            }
        });

        tableBody.addEventListener("click", async (e) => {
            const delBtn = e.target.closest(".btn-delete-vault-doc");
            if (!delBtn) return;
            const docId = delBtn.dataset.id;

            const resp = await fetch(`/api/document-vault/items/${encodeURIComponent(docId)}`, {
                method: "DELETE",
                headers: {
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
            });
            if (resp.ok) {
                showBanner("info", "Document removed from checklist.");
                await refreshVault();
            }
        });
    }

    if (printBtn) {
        printBtn.addEventListener("click", () => window.print());
    }
});
