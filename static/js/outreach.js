document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("outreachGeneratorForm");
    const templateSelect = document.getElementById("outreachTemplate");
    const templateHelpText = document.getElementById("templateHelpText");
    const keyPointsInput = document.getElementById("outreachKeyPoints");
    const generateBtn = document.getElementById("btnGenerateOutreach");

    const subjectInput = document.getElementById("generatedSubjectInput");
    const bodyTextarea = document.getElementById("generatedBodyTextarea");
    const wordCountLabel = document.getElementById("draftWordCount");
    const sourceBadge = document.getElementById("draftSourceBadge");
    const alertBanner = document.getElementById("outreachAlertBanner");

    const copySubjectBtn = document.getElementById("btnCopySubject");
    const copyBodyBtn = document.getElementById("btnCopyEmailBody");
    const copyFullBtn = document.getElementById("btnCopyFullEmail");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function updateWordCount() {
        if (!bodyTextarea || !wordCountLabel) return;
        const trimmed = bodyTextarea.value.trim();
        const words = trimmed ? trimmed.split(/\s+/).length : 0;
        wordCountLabel.textContent = `${words} word${words === 1 ? "" : "s"}`;
    }

    async function copyToClipboard(text, buttonEl, successLabel) {
        if (!text || !text.trim()) {
            showBanner("warning", "Generate or enter draft text first before copying.");
            return;
        }

        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(text);
            } else {
                const helper = document.createElement("textarea");
                helper.value = text;
                document.body.appendChild(helper);
                helper.select();
                document.execCommand("copy");
                document.body.removeChild(helper);
            }

            const originalLabel = buttonEl.textContent;
            buttonEl.textContent = successLabel;
            setTimeout(() => {
                buttonEl.textContent = originalLabel;
            }, 1800);
        } catch (err) {
            showBanner("danger", "Unable to access clipboard. Please select and copy the text manually.");
        }
    }

    if (templateSelect) {
        templateSelect.addEventListener("change", () => {
            const selected = templateSelect.options[templateSelect.selectedIndex];
            if (!selected) return;
            if (templateHelpText) {
                templateHelpText.textContent = selected.dataset.description || "";
            }
            if (keyPointsInput && selected.dataset.placeholder) {
                keyPointsInput.placeholder = selected.dataset.placeholder;
            }
        });
    }

    if (bodyTextarea) {
        bodyTextarea.addEventListener("input", updateWordCount);
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(form);
            const payload = Object.fromEntries(formData.entries());

            generateBtn.disabled = true;
            const originalText = generateBtn.textContent;
            generateBtn.textContent = "Generating Draft...";

            try {
                const response = await fetch("/api/generate-outreach", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify(payload),
                });

                const data = await response.json();
                if (!response.ok || !data.success) {
                    showBanner("danger", data.message || "Could not generate email draft.");
                    return;
                }

                if (subjectInput) subjectInput.value = data.subject || "";
                if (bodyTextarea) bodyTextarea.value = data.body || "";
                updateWordCount();

                if (sourceBadge) {
                    sourceBadge.classList.remove("d-none");
                    sourceBadge.textContent = data.source === "ai" ? "AI Draft" : "Template Draft";
                }
                showBanner("success", `Generated "${data.template_label}" draft. Edit freely below and copy when ready.`);
            } catch (err) {
                showBanner("danger", "Network error while generating draft. Please try again.");
            } finally {
                generateBtn.disabled = false;
                generateBtn.textContent = originalText;
            }
        });
    }

    if (copySubjectBtn) {
        copySubjectBtn.addEventListener("click", () => {
            copyToClipboard(subjectInput ? subjectInput.value : "", copySubjectBtn, "Copied Subject!");
        });
    }

    if (copyBodyBtn) {
        copyBodyBtn.addEventListener("click", () => {
            copyToClipboard(bodyTextarea ? bodyTextarea.value : "", copyBodyBtn, "Copied!");
        });
    }

    if (copyFullBtn) {
        copyFullBtn.addEventListener("click", () => {
            const subj = subjectInput ? subjectInput.value.trim() : "";
            const body = bodyTextarea ? bodyTextarea.value.trim() : "";
            const combined = subj ? `Subject: ${subj}\n\n${body}` : body;
            copyToClipboard(combined, copyFullBtn, "Copied All!");
        });
    }
});
