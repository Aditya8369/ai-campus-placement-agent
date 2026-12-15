document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("driveNoticeForm");
    const alertBanner = document.getElementById("noticeAlertBanner");
    const waTextarea = document.getElementById("outputWaBroadcast");
    const waBadge = document.getElementById("waCharCountBadge");
    const emailSubjectInput = document.getElementById("outputEmailSubject");
    const emailBodyTextarea = document.getElementById("outputFormalEmail");

    const copyWaBtn = document.getElementById("btnCopyWaBroadcast");
    const copySubjBtn = document.getElementById("btnCopyEmailSubject");
    const copyEmailBtn = document.getElementById("btnCopyFormalEmail");
    const exportMdBtn = document.getElementById("btnExportDriveNoticeMd");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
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

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const resp = await fetch("/api/drive-notice/format", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(collectPayload()),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not format drive notice.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            const n = data.notice;
            if (waTextarea) waTextarea.value = n.whatsapp_telegram_message || "";
            if (waBadge) waBadge.textContent = `${n.telemetry.whatsapp_chars} chars`;
            if (emailSubjectInput) emailSubjectInput.value = n.formal_email_subject || "";
            if (emailBodyTextarea) emailBodyTextarea.value = n.formal_email_body || "";
        });
    }

    async function copyWithFeedback(text, btnEl) {
        if (!text) return;
        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(text);
            }
            const orig = btnEl.textContent;
            btnEl.textContent = "Copied!";
            setTimeout(() => {
                btnEl.textContent = orig;
            }, 1500);
        } catch (err) {
            showBanner("danger", "Unable to access clipboard.");
        }
    }

    if (copyWaBtn && waTextarea) {
        copyWaBtn.addEventListener("click", () => copyWithFeedback(waTextarea.value, copyWaBtn));
    }
    if (copySubjBtn && emailSubjectInput) {
        copySubjBtn.addEventListener("click", () => copyWithFeedback(emailSubjectInput.value, copySubjBtn));
    }
    if (copyEmailBtn && emailBodyTextarea) {
        copyEmailBtn.addEventListener("click", () => copyWithFeedback(emailBodyTextarea.value, copyEmailBtn));
    }

    if (exportMdBtn) {
        exportMdBtn.addEventListener("click", async () => {
            const payload = collectPayload();
            const resp = await fetch("/api/drive-notice/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            if (!resp.ok) {
                const err = await resp.json().catch(() => ({}));
                showBanner("danger", err.message || "Fill in company, role, and deadline before exporting.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            const slug = (payload.company_name || "Campus_Drive").replace(/[^A-Za-z0-9_-]+/g, "_");
            a.href = url;
            a.download = `${slug}_Drive_Notice.md`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
