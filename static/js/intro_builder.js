document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("introBuilderForm");
    const generateBtn = document.getElementById("btnGenerateIntros");
    const alertBanner = document.getElementById("introAlertBanner");
    const SPEAKING_WPM = 140;

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function updateMetricsForTier(tierKey, text) {
        const trimmed = (text || "").trim();
        const wordCount = trimmed ? trimmed.split(/\s+/).length : 0;
        const estSeconds = wordCount > 0 ? Math.ceil((wordCount / SPEAKING_WPM) * 60) : 0;

        const wordEl = document.getElementById(`wordCount-${tierKey}`);
        const timeEl = document.getElementById(`speakingTime-${tierKey}`);
        if (wordEl) wordEl.textContent = String(wordCount);
        if (timeEl) timeEl.textContent = `~${estSeconds}s`;
    }

    // Live recalculation when user edits any of the 3 textareas
    document.querySelectorAll(".intro-script-editor").forEach((textarea) => {
        textarea.addEventListener("input", () => {
            const tierKey = textarea.dataset.tier;
            if (tierKey) {
                updateMetricsForTier(tierKey, textarea.value);
            }
        });
    });

    // Clipboard copy buttons for each version
    document.querySelectorAll(".btn-copy-intro").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const tierKey = btn.dataset.tier;
            const textarea = document.getElementById(`introTextarea-${tierKey}`);
            const text = textarea ? textarea.value : "";

            if (!text.trim()) {
                showBanner("warning", "Generate or write a script first before copying.");
                return;
            }

            try {
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    await navigator.clipboard.writeText(text);
                } else {
                    textarea.select();
                    document.execCommand("copy");
                }
                const originalText = btn.textContent;
                btn.textContent = "Copied!";
                setTimeout(() => {
                    btn.textContent = originalText;
                }, 1800);
            } catch (err) {
                showBanner("danger", "Unable to access clipboard. Please copy the text manually.");
            }
        });
    });

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(form);
            const payload = Object.fromEntries(formData.entries());

            generateBtn.disabled = true;
            const originalLabel = generateBtn.textContent;
            generateBtn.textContent = "Generating Scripts...";

            try {
                const resp = await fetch("/api/intro/generate", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify(payload),
                });
                const data = await resp.json();

                if (!resp.ok || !data.success) {
                    showBanner("danger", data.message || "Failed to generate introduction scripts.");
                    return;
                }

                const versions = data.versions || {};
                ["30s", "60s", "90s"].forEach((tierKey) => {
                    const item = versions[tierKey];
                    if (!item) return;

                    const textarea = document.getElementById(`introTextarea-${tierKey}`);
                    if (textarea) {
                        textarea.value = item.text || "";
                    }
                    updateMetricsForTier(tierKey, item.text || "");

                    if (item.structure) {
                        const pEl = document.getElementById(`structPresent-${tierKey}`);
                        const pastEl = document.getElementById(`structPast-${tierKey}`);
                        const fEl = document.getElementById(`structFuture-${tierKey}`);
                        if (pEl) pEl.textContent = item.structure.present || "";
                        if (pastEl) pastEl.textContent = item.structure.past || "";
                        if (fEl) fEl.textContent = item.structure.future || "";
                    }
                });

                showBanner(
                    "success",
                    "Generated 30s, 60s, and 90s introductions following a Present → Past → Future flow. Edit any version below—word count and speaking time update live."
                );
            } catch (err) {
                showBanner("danger", "Network error while generating introductions. Please try again.");
            } finally {
                generateBtn.disabled = false;
                generateBtn.textContent = originalLabel;
            }
        });
    }
});
