document.addEventListener("DOMContentLoaded", () => {
    const categorySelect = document.getElementById("gdCategorySelect");
    const topicSelect = document.getElementById("gdTopicSelect");
    const randomTopicBtn = document.getElementById("btnNewRandomTopic");
    const activeTopicText = document.getElementById("activeGdTopicText");
    const activeTopicHint = document.getElementById("activeGdTopicHint");

    const timerToggle = document.getElementById("toggleTwoMinuteTimer");
    const timerDisplay = document.getElementById("gdTimerDisplay");
    const resetTimerBtn = document.getElementById("btnResetGdTimer");

    const form = document.getElementById("gdPracticeForm");
    const forInput = document.getElementById("gdPointsFor");
    const againstInput = document.getElementById("gdPointsAgainst");
    const neutralInput = document.getElementById("gdPointsNeutral");
    const wordCounter = document.getElementById("gdTotalWordCounter");
    const evaluateBtn = document.getElementById("btnEvaluateGd");
    const alertBanner = document.getElementById("gdAlertBanner");

    const feedbackPanel = document.getElementById("gdFeedbackPanel");
    const overallBadge = document.getElementById("gdOverallScoreBadge");
    const structureBadge = document.getElementById("scoreStructureBadge");
    const balanceBadge = document.getElementById("scoreBalanceBadge");
    const examplesBadge = document.getElementById("scoreExamplesBadge");
    const structureText = document.getElementById("feedbackStructureText");
    const balanceText = document.getElementById("feedbackBalanceText");
    const examplesText = document.getElementById("feedbackExamplesText");
    const pacingNote = document.getElementById("gdPacingNote");
    const openingLineEl = document.getElementById("suggestedOpeningLine");
    const closingLineEl = document.getElementById("suggestedClosingLine");

    const TIMER_DURATION_SECONDS = 120;
    let remainingSeconds = TIMER_DURATION_SECONDS;
    let timerInterval = null;

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function showAlert(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function formatSeconds(sec) {
        const mins = Math.floor(sec / 60);
        const secs = sec % 60;
        return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
    }

    function updateTimerDisplay() {
        if (!timerDisplay) return;
        timerDisplay.textContent = formatSeconds(remainingSeconds);
        if (timerToggle && timerToggle.checked) {
            if (remainingSeconds <= 15) {
                timerDisplay.className = "badge bg-danger fs-6 font-monospace";
            } else {
                timerDisplay.className = "badge bg-primary fs-6 font-monospace";
            }
        } else {
            timerDisplay.className = "badge bg-secondary fs-6 font-monospace";
        }
    }

    function stopTimer() {
        if (timerInterval) {
            clearInterval(timerInterval);
            timerInterval = null;
        }
    }

    function startTwoMinuteTimer() {
        stopTimer();
        remainingSeconds = TIMER_DURATION_SECONDS;
        updateTimerDisplay();
        if (resetTimerBtn) resetTimerBtn.classList.remove("d-none");

        timerInterval = setInterval(() => {
            remainingSeconds -= 1;
            updateTimerDisplay();

            if (remainingSeconds === 15) {
                showAlert("warning", "15 seconds remaining on your 2-minute GD practice timer!");
            }

            if (remainingSeconds <= 0) {
                stopTimer();
                remainingSeconds = 0;
                updateTimerDisplay();
                showAlert("info", "Time is up (2:00)! Submitting your points for evaluation...");
                if (form) {
                    form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
                }
            }
        }, 1000);
    }

    if (timerToggle) {
        timerToggle.addEventListener("change", () => {
            if (timerToggle.checked) {
                startTwoMinuteTimer();
            } else {
                stopTimer();
                remainingSeconds = TIMER_DURATION_SECONDS;
                updateTimerDisplay();
                if (resetTimerBtn) resetTimerBtn.classList.add("d-none");
            }
        });
    }

    if (resetTimerBtn) {
        resetTimerBtn.addEventListener("click", () => {
            if (timerToggle && timerToggle.checked) {
                startTwoMinuteTimer();
            }
        });
    }

    function updateWordCount() {
        const combined = [
            forInput ? forInput.value : "",
            againstInput ? againstInput.value : "",
            neutralInput ? neutralInput.value : "",
        ]
            .join(" ")
            .trim();
        const count = combined ? combined.split(/\s+/).length : 0;
        if (wordCounter) {
            wordCounter.textContent = `${count} total word${count === 1 ? "" : "s"}`;
        }
    }

    [forInput, againstInput, neutralInput].forEach((el) => {
        if (el) el.addEventListener("input", updateWordCount);
    });

    async function loadCategoryTopics(pickRandom = false) {
        const category = categorySelect ? categorySelect.value : "technology";
        const resp = await fetch(
            `/api/gd/topics?category=${encodeURIComponent(category)}&random=${pickRandom ? "true" : "false"}`
        );
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showAlert("danger", data.message || "Unable to load GD topics.");
            return;
        }

        if (topicSelect && Array.isArray(data.topics)) {
            topicSelect.innerHTML = "";
            data.topics.forEach((t) => {
                const opt = document.createElement("option");
                opt.value = t.title;
                opt.textContent = t.title;
                opt.dataset.hint = t.hint || "";
                if (data.selected_topic && t.title === data.selected_topic.title) {
                    opt.selected = true;
                }
                topicSelect.appendChild(opt);
            });
        }

        if (activeTopicText && data.selected_topic) {
            activeTopicText.textContent = data.selected_topic.title;
        }
        if (activeTopicHint && data.selected_topic) {
            activeTopicHint.textContent = data.selected_topic.hint || "";
        }

        if (timerToggle && timerToggle.checked) {
            startTwoMinuteTimer();
        }
    }

    if (categorySelect) {
        categorySelect.addEventListener("change", () => loadCategoryTopics(false));
    }

    if (randomTopicBtn) {
        randomTopicBtn.addEventListener("click", () => loadCategoryTopics(true));
    }

    if (topicSelect) {
        topicSelect.addEventListener("change", () => {
            const selectedOpt = topicSelect.options[topicSelect.selectedIndex];
            if (!selectedOpt) return;
            if (activeTopicText) activeTopicText.textContent = selectedOpt.value;
            if (activeTopicHint) activeTopicHint.textContent = selectedOpt.dataset.hint || "";
        });
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const isTimed = Boolean(timerToggle && timerToggle.checked);
            const secondsUsed = isTimed ? TIMER_DURATION_SECONDS - remainingSeconds : null;
            stopTimer();

            const payload = {
                category: categorySelect ? categorySelect.value : "technology",
                topic: activeTopicText ? activeTopicText.textContent.trim() : "",
                points_for: forInput ? forInput.value : "",
                points_against: againstInput ? againstInput.value : "",
                points_neutral: neutralInput ? neutralInput.value : "",
                timed_mode: isTimed,
                seconds_used: secondsUsed,
            };

            evaluateBtn.disabled = true;
            const origLabel = evaluateBtn.textContent;
            evaluateBtn.textContent = "Evaluating...";

            try {
                const resp = await fetch("/api/gd/evaluate", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify(payload),
                });
                const data = await resp.json();
                if (!resp.ok || !data.success) {
                    showAlert("danger", data.message || "Could not evaluate GD response.");
                    return;
                }

                const ev = data.evaluation;
                if (feedbackPanel) feedbackPanel.classList.remove("d-none");
                if (overallBadge) overallBadge.textContent = `Overall Score: ${ev.overall_score}/100`;
                if (structureBadge) structureBadge.textContent = `${ev.scores.structure}/100`;
                if (balanceBadge) balanceBadge.textContent = `${ev.scores.balance}/100`;
                if (examplesBadge) examplesBadge.textContent = `${ev.scores.examples}/100`;
                if (structureText) structureText.textContent = ev.feedback.structure || "";
                if (balanceText) balanceText.textContent = ev.feedback.balance || "";
                if (examplesText) examplesText.textContent = ev.feedback.examples || "";

                if (pacingNote) {
                    if (ev.feedback.pacing) {
                        pacingNote.textContent = ev.feedback.pacing;
                        pacingNote.classList.remove("d-none");
                    } else {
                        pacingNote.classList.add("d-none");
                    }
                }

                if (openingLineEl) openingLineEl.textContent = ev.suggested_opening_line || "";
                if (closingLineEl) closingLineEl.textContent = ev.suggested_closing_line || "";
                feedbackPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
            } catch (err) {
                showAlert("danger", "Network error while evaluating your GD response.");
            } finally {
                evaluateBtn.disabled = false;
                evaluateBtn.textContent = origLabel;
            }
        });
    }
});
