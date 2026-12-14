document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("offerClauseAuditForm");
    const alertBanner = document.getElementById("checklistAlertBanner");
    const exportMdBtn = document.getElementById("btnExportChecklistMd");
    const exportJsonBtn = document.getElementById("btnExportChecklistJson");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function collectPayload(format) {
        const checked_clause_ids = Array.from(
            document.querySelectorAll(".clause-verified-checkbox:checked")
        ).map((cb) => cb.value);

        return {
            company_name: document.getElementById("offerCompanyName")?.value || "",
            offer_text: document.getElementById("offerLetterText")?.value || "",
            checked_clause_ids,
            ...(format ? { format } : {}),
        };
    }

    function updateSummaryCounters(summary) {
        if (!summary) return;
        document.getElementById("statRedFlags").textContent = String(summary.red_flags_detected ?? 0);
        document.getElementById("statVerifiedClauses").textContent = String(summary.verified_clauses ?? 0);
        document.getElementById("statTotalClauses").textContent = String(summary.total_clauses ?? 0);
    }

    function renderAuditResults(data) {
        if (!data) return;
        updateSummaryCounters(data.summary);

        (data.clauses || []).forEach((item) => {
            const card = document.querySelector(`.clause-review-card[data-clause-id="${item.id}"]`);
            const badge = document.getElementById(`badge-${item.id}`);
            const redFlagBox = document.getElementById(`redflag-${item.id}`);
            if (!card || !badge || !redFlagBox) return;

            card.classList.remove("border-danger", "border-success");
            if (item.has_red_flag) {
                card.classList.add("border-danger");
                badge.className = "badge bg-danger clause-status-badge";
                badge.textContent = "Red Flag Detected";
                redFlagBox.classList.remove("d-none");
                const excerpt = (item.matched_snippets || [])[0] || "";
                redFlagBox.textContent = excerpt
                    ? `Red Flag Excerpt Found: "${excerpt}"`
                    : "Potential red-flag wording detected in offer letter.";
            } else if (item.is_verified) {
                card.classList.add("border-success");
                badge.className = "badge bg-success clause-status-badge";
                badge.textContent = "Reviewed & Verified";
                redFlagBox.classList.add("d-none");
            } else {
                badge.className = "badge bg-light text-dark border clause-status-badge";
                badge.textContent = "Pending Review";
                redFlagBox.classList.add("d-none");
            }
        });
    }

    async function runAudit() {
        const payload = collectPayload();
        if (!payload.offer_text.trim() && payload.checked_clause_ids.length === 0) {
            updateSummaryCounters({
                red_flags_detected: 0,
                verified_clauses: 0,
                total_clauses: document.querySelectorAll(".clause-review-card").length,
            });
            return;
        }

        const resp = await fetch("/api/offer-checklist/audit", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(payload),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Could not audit offer clauses.");
            return;
        }

        if (alertBanner) alertBanner.classList.add("d-none");
        renderAuditResults(data);
    }

    async function downloadChecklist(format) {
        const payload = collectPayload(format);
        const resp = await fetch("/api/offer-checklist/export", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(payload),
        });

        if (!resp.ok) {
            const err = await resp.json().catch(() => ({}));
            showBanner("danger", err.message || "Please paste offer text or check at least one clause before exporting.");
            return;
        }

        if (alertBanner) alertBanner.classList.add("d-none");
        const blob = await resp.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = format === "json" ? "offer_letter_clause_checklist.json" : "offer_letter_clause_checklist.md";
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            await runAudit();
        });
    }

    document.querySelectorAll(".clause-verified-checkbox").forEach((cb) => {
        cb.addEventListener("change", () => {
            const checkedCount = document.querySelectorAll(".clause-verified-checkbox:checked").length;
            document.getElementById("statVerifiedClauses").textContent = String(checkedCount);
            runAudit();
        });
    });

    document.addEventListener("click", async (e) => {
        const copyBtn = e.target.closest(".btn-copy-hr-question");
        if (!copyBtn) return;
        const question = copyBtn.dataset.question || "";
        if (!question) return;

        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(question);
            }
            const orig = copyBtn.textContent;
            copyBtn.textContent = "Copied!";
            setTimeout(() => {
                copyBtn.textContent = orig;
            }, 1600);
        } catch (err) {
            showBanner("danger", "Unable to access clipboard.");
        }
    });

    if (exportMdBtn) exportMdBtn.addEventListener("click", () => downloadChecklist("markdown"));
    if (exportJsonBtn) exportJsonBtn.addEventListener("click", () => downloadChecklist("json"));
});
