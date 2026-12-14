document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("offerAuditorForm");
    const textarea = document.getElementById("offerLetterTextarea");
    const sampleBtn = document.getElementById("btnLoadSampleOffer");
    const exportBtn = document.getElementById("btnExportOfferAuditMd");
    const copyHrBtn = document.getElementById("btnCopyHrQuestions");
    const alertBanner = document.getElementById("offerAlertBanner");
    const resultsSection = document.getElementById("offerAuditResultsSection");

    const SAMPLE_OFFER_TEXT =
        "1. Compensation & Variable Pay: Your Total CTC is INR 12,00,000 per annum, inclusive of a 15% performance bonus payable strictly if you are active on rolls on the payout date.\n" +
        "2. Service Bond: Given specialized onboarding, you agree to execute a Service Agreement for a minimum service period of 24 months. Early resignation will attract liquidated damages of Rs. 2,00,000.\n" +
        "3. Notice Period: Following confirmation, termination by either party requires prior written notice of 90 days. Buyout in lieu of notice is at the sole discretion of the Company.\n" +
        "4. Intellectual Property: All inventions and software conceived during employment shall be the exclusive intellectual property of the Company.";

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

    function renderAudit(audit) {
        if (!audit || !resultsSection) return;
        resultsSection.classList.remove("d-none");

        const s = audit.summary;
        document.getElementById("statOfferCautionScore").textContent = `${s.caution_score} / 100`;
        document.getElementById("statOfferBondAmount").textContent =
            s.detected_bond_amount !== "None detected"
                ? `${s.detected_bond_amount} (${s.detected_bond_duration})`
                : "None detected";
        document.getElementById("statOfferNoticePeriod").textContent = s.detected_notice_period;
        document.getElementById("statOfferVariableShare").textContent = s.detected_variable_share;

        const clausesBox = document.getElementById("flaggedClausesContainer");
        if (clausesBox) {
            const clauses = audit.flagged_clauses || [];
            clausesBox.innerHTML = clauses.length
                ? clauses
                    .map((cl) => {
                        const sevBadge =
                            cl.severity === "High"
                                ? "bg-danger"
                                : cl.severity === "Medium"
                                    ? "bg-warning text-dark"
                                    : "bg-secondary";
                        const excerptsHtml = (cl.matched_excerpts || [])
                            .map(
                                (ex) =>
                                    `<div class="p-2 rounded bg-body-tertiary border small font-monospace mt-1">"${escapeHtml(
                                        ex
                                    )}"</div>`
                            )
                            .join("");

                        return `
                <article class="border rounded p-3">
                  <div class="d-flex justify-content-between align-items-center gap-2 mb-1">
                    <strong class="small">${escapeHtml(cl.title)}</strong>
                    <span class="badge ${sevBadge}">${escapeHtml(cl.severity)}</span>
                  </div>
                  <div class="small text-muted mb-1">${escapeHtml(cl.why_it_matters)}</div>
                  ${excerptsHtml}
                </article>`;
                    })
                    .join("")
                : '<p class="small text-success mb-0">No high-caution bond, extended notice, or restrictive IP clauses matched.</p>';
        }

        const hrList = document.getElementById("hrQuestionsOrderedList");
        if (hrList) {
            const qs = audit.hr_questions || [];
            hrList.innerHTML = qs.length
                ? qs
                    .map(
                        (q) => `
              <li>
                <span class="badge bg-light text-dark border me-1">${escapeHtml(q.category)}</span>
                ${escapeHtml(q.question)}
              </li>`
                    )
                    .join("")
                : "<li>Confirm joining date, base location, and monthly CTC break-up annexure.</li>";
        }
    }

    if (sampleBtn && textarea) {
        sampleBtn.addEventListener("click", () => {
            textarea.value = SAMPLE_OFFER_TEXT;
        });
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const offer_text = textarea ? textarea.value : "";

            const resp = await fetch("/api/offer-auditor/audit", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ offer_text }),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not scan offer letter clauses.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            renderAudit(data.audit);
        });
    }

    if (copyHrBtn) {
        copyHrBtn.addEventListener("click", async () => {
            const items = Array.from(document.querySelectorAll("#hrQuestionsOrderedList li")).map(
                (li, idx) => `${idx + 1}. ${li.textContent.trim()}`
            );
            if (!items.length) return;
            try {
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    await navigator.clipboard.writeText(items.join("\n"));
                }
                const orig = copyHrBtn.textContent;
                copyHrBtn.textContent = "Copied!";
                setTimeout(() => {
                    copyHrBtn.textContent = orig;
                }, 1500);
            } catch (err) {
                showBanner("danger", "Unable to access clipboard.");
            }
        });
    }

    if (exportBtn) {
        exportBtn.addEventListener("click", async () => {
            const offer_text = textarea ? textarea.value : "";
            const resp = await fetch("/api/offer-auditor/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ offer_text }),
            });
            if (!resp.ok) {
                const err = await resp.json().catch(() => ({}));
                showBanner("danger", err.message || "Paste offer letter clauses before exporting.");
                return;
            }

            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "offer_letter_clause_audit.md";
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
