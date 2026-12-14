document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("followupComposerForm");
    const alertBanner = document.getElementById("followupAlertBanner");
    const telemetryBadge = document.getElementById("followupTelemetryBadge");
    const windowBanner = document.getElementById("followupWindowBanner");
    const subjectInput = document.getElementById("followupSubjectOutput");
    const bodyTextarea = document.getElementById("followupBodyOutput");
    const copySubjectBtn = document.getElementById("btnCopyFollowupSubject");
    const copyBodyBtn = document.getElementById("btnCopyFollowupBody");
    const tipBox = document.getElementById("followupTipBox");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function updateWordCounter() {
        if (!telemetryBadge || !bodyTextarea) return;
        const words = bodyTextarea.value.trim().split(/\s+/).filter(Boolean).length;
        const readSec = words > 0 ? Math.max(15, Math.round((words / 200) * 60)) : 0;
        telemetryBadge.textContent = `${words} words (~${readSec}s read)`;
    }

    if (bodyTextarea) {
        bodyTextarea.addEventListener("input", updateWordCounter);
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(form);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/followup-composer/compose", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not compose follow-up email.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            const em = data.email;
            if (subjectInput) subjectInput.value = em.subject || "";
            if (bodyTextarea) bodyTextarea.value = em.body || "";
            if (windowBanner) {
                windowBanner.innerHTML = `<strong>Recommended Send Window:</strong> ${em.recommended_window}`;
            }
            if (tipBox && Array.isArray(em.tips) && em.tips.length) {
                tipBox.innerHTML = `<strong>Etiquette Tip:</strong> ${em.tips[0]}`;
            }
            updateWordCounter();
        });
    }

    async function copyToClipboard(text, btnEl) {
        if (!text) return;
        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(text);
            }
            const orig = btnEl.textContent;
            btnEl.textContent = "Copied!";
            setTimeout(() => {
                btnEl.textContent = orig;
            }, 1600);
        } catch (err) {
            showBanner("danger", "Unable to access clipboard.");
        }
    }

    if (copySubjectBtn && subjectInput) {
        copySubjectBtn.addEventListener("click", () =>
            copyToClipboard(subjectInput.value, copySubjectBtn)
        );
    }

    if (copyBodyBtn && bodyTextarea) {
        copyBodyBtn.addEventListener("click", () =>
            copyToClipboard(bodyTextarea.value, copyBodyBtn)
        );
    }
});
