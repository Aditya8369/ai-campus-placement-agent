document.addEventListener("DOMContentLoaded", () => {
    const timerDisplay = document.getElementById("gdPitchTimerDisplay");
    const startTimerBtn = document.getElementById("btnStartGdTimer");
    const pauseTimerBtn = document.getElementById("btnPauseGdTimer");
    const resetTimerBtn = document.getElementById("btnResetGdTimer");

    const categoryFilter = document.getElementById("gdCategoryFilter");
    const topicSelect = document.getElementById("gdTopicSelect");
    const stanceSelect = document.getElementById("gdStanceSelect");
    const customNotesTextarea = document.getElementById("gdCustomNotesTextarea");
    const refreshBriefBtn = document.getElementById("btnRefreshGdBrief");
    const exportMdBtn = document.getElementById("btnExportGdMarkdown");
    const alertBanner = document.getElementById("gdAlertBanner");

    const TWO_MINUTES_SECONDS = 120;
    let remainingSeconds = TWO_MINUTES_SECONDS;
    let intervalId = null;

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

    function renderTimer() {
        if (!timerDisplay) return;
        const mins = Math.floor(remainingSeconds / 60);
        const secs = remainingSeconds % 60;
        timerDisplay.textContent = `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;

        if (remainingSeconds === 0) {
            timerDisplay.className = "badge bg-danger fs-5 font-monospace";
        } else if (remainingSeconds <= 20) {
            timerDisplay.className = "badge bg-warning text-dark fs-5 font-monospace";
        } else {
            timerDisplay.className = "badge bg-primary fs-5 font-monospace";
        }
    }

    function startTimer() {
        if (intervalId) return;
        if (remainingSeconds <= 0) remainingSeconds = TWO_MINUTES_SECONDS;
        intervalId = setInterval(() => {
            if (remainingSeconds > 0) {
                remainingSeconds -= 1;
                renderTimer();
            } else {
                clearInterval(intervalId);
                intervalId = null;
                showBanner("warning", "2:00 pitch window complete! Practice delivering your closing synthesis in under 20 seconds.");
            }
        }, 1000);
    }

    function pauseTimer() {
        if (intervalId) {
            clearInterval(intervalId);
            intervalId = null;
        }
    }

    function resetTimer() {
        pauseTimer();
        remainingSeconds = TWO_MINUTES_SECONDS;
        if (alertBanner) alertBanner.classList.add("d-none");
        renderTimer();
    }

    function renderBrief(brief) {
        if (!brief) return;
        document.getElementById("gdBriefTopicTitle").textContent = brief.title;
        document.getElementById(
            "gdDurationTelemetryBadge"
        ).textContent = `~${brief.telemetry.estimated_speaking_seconds}s (${brief.telemetry.word_count}w)`;
        document.getElementById("gdContextSummary").textContent = brief.context_summary;
        document.getElementById("gdOpeningHookText").textContent = `"${brief.opening_hook}"`;
        document.getElementById("gdClosingSynthesisText").textContent = brief.closing_synthesis;

        const ptsList = document.getElementById("gdTalkingPointsList");
        if (ptsList) {
            ptsList.innerHTML = (brief.talking_points || [])
                .map((pt) => `<li>${escapeHtml(pt)}</li>`)
                .join("");
        }

        const statsList = document.getElementById("gdDataStatsList");
        if (statsList) {
            statsList.innerHTML = (brief.data_statistics || [])
                .map((st) => `<li>${escapeHtml(st)}</li>`)
                .join("");
        }
    }

    async function regenerateBrief() {
        const payload = {
            topic_id: topicSelect ? topicSelect.value : "ai_entry_level_jobs",
            stance: stanceSelect ? stanceSelect.value : "balanced",
            custom_notes: customNotesTextarea ? customNotesTextarea.value : "",
        };

        const resp = await fetch("/api/gd-prep/brief", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(payload),
        });
        const data = await resp.json();
        if (resp.ok && data.success) {
            renderBrief(data.brief);
        }
    }

    if (categoryFilter && topicSelect) {
        categoryFilter.addEventListener("change", async () => {
            const cat = categoryFilter.value;
            const resp = await fetch(`/api/gd-prep/topics?category=${encodeURIComponent(cat)}`);
            const data = await resp.json();
            if (resp.ok && data.success && Array.isArray(data.topics)) {
                topicSelect.innerHTML = data.topics
                    .map((t) => `<option value="${escapeHtml(t.id)}">${escapeHtml(t.title)}</option>`)
                    .join("");
                await regenerateBrief();
            }
        });
    }

    if (topicSelect) topicSelect.addEventListener("change", regenerateBrief);
    if (stanceSelect) stanceSelect.addEventListener("change", regenerateBrief);
    if (refreshBriefBtn) refreshBriefBtn.addEventListener("click", regenerateBrief);

    if (startTimerBtn) startTimerBtn.addEventListener("click", startTimer);
    if (pauseTimerBtn) pauseTimerBtn.addEventListener("click", pauseTimer);
    if (resetTimerBtn) resetTimerBtn.addEventListener("click", resetTimer);

    if (exportMdBtn) {
        exportMdBtn.addEventListener("click", async () => {
            const payload = {
                topic_id: topicSelect ? topicSelect.value : "ai_entry_level_jobs",
                stance: stanceSelect ? stanceSelect.value : "balanced",
                custom_notes: customNotesTextarea ? customNotesTextarea.value : "",
            };

            const resp = await fetch("/api/gd-prep/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            if (!resp.ok) return;

            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `${payload.topic_id}_GD_Brief.md`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }

    renderTimer();
});
