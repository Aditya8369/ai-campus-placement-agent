document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("outreachComposerForm");
    const channelSelect = document.getElementById("outreachChannelSelect");
    const alertBanner = document.getElementById("outreachAlertBanner");
    const budgetBadge = document.getElementById("outreachCharBudgetBadge");
    const subjectWrapper = document.getElementById("outreachSubjectWrapper");
    const subjectInput = document.getElementById("generatedSubjectInput");
    const bodyTextarea = document.getElementById("generatedBodyTextarea");
    const copySubjectBtn = document.getElementById("btnCopySubject");
    const copyBodyBtn = document.getElementById("btnCopyMessageBody");
    const tipsBox = document.getElementById("outreachTipsBox");

    const CHANNEL_LIMITS = {
        linkedin_connection: 300,
        referral_email: 1600,
        five_day_followup: 750,
        hiring_manager_cold: 1200,
    };

    let activeMaxChars = 300;

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function updateLiveCharCounter() {
        if (!budgetBadge || !bodyTextarea) return;
        const len = bodyTextarea.value.length;
        const within = len <= activeMaxChars;
        budgetBadge.textContent = `${len} / ${activeMaxChars} chars`;
        budgetBadge.className = `badge ${within ? "bg-success" : "bg-danger"} font-monospace`;
    }

    if (channelSelect) {
        channelSelect.addEventListener("change", () => {
            activeMaxChars = CHANNEL_LIMITS[channelSelect.value] || 1000;
            updateLiveCharCounter();
        });
    }

    if (bodyTextarea) {
        bodyTextarea.addEventListener("input", updateLiveCharCounter);
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(form);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/outreach-writer/compose", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not generate outreach message.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            const msg = data.message_data;
            activeMaxChars = msg.telemetry.max_chars;

            if (subjectWrapper && subjectInput) {
                if (msg.has_subject) {
                    subjectWrapper.classList.remove("d-none");
                    subjectInput.value = msg.subject || "";
                } else {
                    subjectWrapper.classList.add("d-none");
                    subjectInput.value = "";
                }
            }

            if (bodyTextarea) {
                bodyTextarea.value = msg.body || "";
            }

            if (tipsBox && Array.isArray(msg.tips) && msg.tips.length) {
                tipsBox.innerHTML = `<strong>Outreach Tip:</strong> ${msg.tips[0]}`;
            }

            updateLiveCharCounter();
        });
    }

    async function copyTextWithFeedback(text, btnEl) {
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
            copyTextWithFeedback(subjectInput.value, copySubjectBtn)
        );
    }

    if (copyBodyBtn && bodyTextarea) {
        copyBodyBtn.addEventListener("click", () =>
            copyTextWithFeedback(bodyTextarea.value, copyBodyBtn)
        );
    }

    updateLiveCharCounter();
});
