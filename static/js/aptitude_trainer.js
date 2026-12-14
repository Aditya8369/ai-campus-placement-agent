document.addEventListener("DOMContentLoaded", () => {
    const initialQuizEl = document.getElementById("initialAptitudeQuizData");
    let currentQuiz = initialQuizEl ? JSON.parse(initialQuizEl.textContent) : { questions: [], time_limit_seconds: 480 };

    const timerDisplay = document.getElementById("aptitudeTimerDisplay");
    const newTestBtn = document.getElementById("btnStartNewAptitudeTest");
    const quizForm = document.getElementById("aptitudeQuizForm");
    const questionsContainer = document.getElementById("aptitudeQuestionsContainer");
    const submitBtn = document.getElementById("btnSubmitAptitudeQuiz");
    const alertBanner = document.getElementById("aptitudeAlertBanner");
    const resultsSummary = document.getElementById("aptitudeResultsSummary");

    let totalLimitSeconds = currentQuiz.time_limit_seconds || 480;
    let remainingSeconds = totalLimitSeconds;
    let elapsedSeconds = 0;
    let timerHandle = null;
    let isSubmitted = false;
    let questionTimings = {};
    let activeCardId = null;
    let activeEnteredAt = null;

    function flushTrainerQuestionTime() {
        if (activeCardId && activeEnteredAt !== null) {
            const sec = Math.max(0, (Date.now() - activeEnteredAt) / 1000);
            questionTimings[activeCardId] = Number(((questionTimings[activeCardId] || 0) + sec).toFixed(1));
        }
        activeEnteredAt = Date.now();
    }

    function bindQuestionTimingListeners() {
        document.querySelectorAll(".apt-question-card").forEach((card) => {
            if (card.dataset.timingBound === "1") return;
            card.dataset.timingBound = "1";
            const qid = card.dataset.questionId;
            const activate = () => {
                if (activeCardId !== qid) {
                    flushTrainerQuestionTime();
                    activeCardId = qid;
                    activeEnteredAt = Date.now();
                }
            };
            card.addEventListener("focusin", activate);
            card.addEventListener("pointerdown", activate);
        });
    }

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

    function formatMmSs(sec) {
        const mins = Math.floor(sec / 60);
        const rem = sec % 60;
        return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
    }

    function stopTimer() {
        if (timerHandle) {
            clearInterval(timerHandle);
            timerHandle = null;
        }
    }

    function startTimer(limitSec) {
        stopTimer();
        isSubmitted = false;
        totalLimitSeconds = limitSec || 480;
        remainingSeconds = totalLimitSeconds;
        elapsedSeconds = 0;
        if (timerDisplay) {
            timerDisplay.textContent = formatMmSs(remainingSeconds);
            timerDisplay.className = "badge bg-primary fs-5 font-monospace";
        }

        timerHandle = setInterval(() => {
            elapsedSeconds += 1;
            remainingSeconds -= 1;

            if (timerDisplay) {
                timerDisplay.textContent = formatMmSs(Math.max(0, remainingSeconds));
                if (remainingSeconds <= 30) {
                    timerDisplay.className = "badge bg-danger fs-5 font-monospace";
                }
            }

            if (remainingSeconds <= 0) {
                stopTimer();
                remainingSeconds = 0;
                showBanner("warning", "Time expired! Auto-submitting your mock test...");
                if (!isSubmitted && quizForm) {
                    quizForm.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
                }
            }
        }, 1000);
    }

    function renderQuestions(quizData) {
        if (!questionsContainer) return;
        if (resultsSummary) resultsSummary.classList.add("d-none");
        if (alertBanner) alertBanner.classList.add("d-none");

        questionsContainer.innerHTML = (quizData.questions || [])
            .map((q) => {
                const optsHtml = (q.options || [])
                    .map(
                        (opt) => `
            <div class="form-check">
              <input
                class="form-check-input apt-option-radio"
                type="radio"
                name="apt_q_${escapeHtml(q.id)}"
                id="opt-${escapeHtml(q.id)}-${opt.index}"
                value="${opt.index}">
              <label class="form-check-label small" for="opt-${escapeHtml(q.id)}-${opt.index}">
                ${escapeHtml(opt.text)}
              </label>
            </div>`
                    )
                    .join("");

                return `
          <fieldset class="card shadow-sm apt-question-card" data-question-id="${escapeHtml(q.id)}">
            <div class="card-header d-flex justify-content-between align-items-center">
              <span class="fw-bold small">Question ${q.question_number} • ${escapeHtml(q.section_label)}</span>
              <span class="badge bg-light text-dark border">${escapeHtml(q.topic)} (${escapeHtml(q.difficulty)})</span>
            </div>
            <div class="card-body">
              <p class="fw-semibold mb-3" style="white-space: pre-line;">${escapeHtml(q.prompt)}</p>
              <div class="vstack gap-2">${optsHtml}</div>
              <div class="alert small mt-3 mb-0 d-none apt-explanation-box" id="exp-${escapeHtml(q.id)}" style="white-space: pre-line;"></div>
            </div>
          </fieldset>`;
            })
            .join("");

        questionTimings = {};
        activeCardId = null;
        activeEnteredAt = Date.now();
        bindQuestionTimingListeners();
        startTimer(quizData.time_limit_seconds);
    }

    async function loadNewQuiz() {
        const activeBtn = document.querySelector(".apt-section-btn.active");
        const section = activeBtn ? activeBtn.dataset.section : "all";
        const resp = await fetch(`/api/aptitude/quiz?section=${encodeURIComponent(section)}&count=8`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            currentQuiz = data;
            renderQuestions(data);
        }
    }

    document.querySelectorAll(".apt-section-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            document.querySelectorAll(".apt-section-btn").forEach((b) => {
                b.classList.remove("active", "btn-primary");
                b.classList.add("btn-outline-primary");
            });
            btn.classList.remove("btn-outline-primary");
            btn.classList.add("active", "btn-primary");
            await loadNewQuiz();
        });
    });

    if (newTestBtn) {
        newTestBtn.addEventListener("click", loadNewQuiz);
    }

    if (quizForm) {
        quizForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            if (isSubmitted) return;
            isSubmitted = true;
            stopTimer();
            flushTrainerQuestionTime();

            const cards = Array.from(document.querySelectorAll(".apt-question-card"));
            const answers = cards.map((card) => {
                const qid = card.dataset.questionId;
                const checked = card.querySelector(".apt-option-radio:checked");
                return {
                    question_id: qid,
                    selected_index: checked ? parseInt(checked.value, 10) : null,
                    time_spent_seconds: questionTimings[qid] !== undefined ? questionTimings[qid] : null,
                };
            });

            submitBtn.disabled = true;
            const origLabel = submitBtn.textContent;
            submitBtn.textContent = "Grading...";

            try {
                const resp = await fetch("/api/aptitude/grade", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify({
                        answers,
                        total_seconds_spent: elapsedSeconds,
                    }),
                });
                const data = await resp.json();
                if (!resp.ok || !data.success) {
                    isSubmitted = false;
                    showBanner("danger", data.message || "Could not grade aptitude quiz.");
                    return;
                }

                if (resultsSummary) resultsSummary.classList.remove("d-none");
                document.getElementById("aptOverallAccuracyBadge").textContent = `${data.overall_accuracy_pct}% Accuracy`;
                document.getElementById("aptFinalScoreText").textContent = `${data.score} / ${data.total_questions}`;
                document.getElementById("aptAvgPaceText").textContent = `${data.pacing.avg_seconds_per_question}s / q`;
                document.getElementById("aptPacingVerdictText").textContent = data.pacing.pacing_verdict;
                document.getElementById("aptTotalTimeText").textContent = `${data.pacing.total_seconds}s`;

                const breakdownContainer = document.getElementById("aptSectionBreakdownContainer");
                if (breakdownContainer) {
                    breakdownContainer.innerHTML = (data.section_breakdown || [])
                        .filter((s) => s.total > 0)
                        .map(
                            (s) => `
              <div class="col-md-4">
                <div class="border rounded p-2">
                  <div class="d-flex justify-content-between small fw-semibold mb-1">
                    <span>${escapeHtml(s.section_label)}</span>
                    <span>${s.correct}/${s.total} (${s.accuracy_pct}%)</span>
                  </div>
                  <div class="progress" style="height: 8px;">
                    <div class="progress-bar bg-success" style="width: ${s.accuracy_pct}%;"></div>
                  </div>
                </div>
              </div>`
                        )
                        .join("");
                }

                (data.results || []).forEach((item) => {
                    const card = document.querySelector(`.apt-question-card[data-question-id="${item.id}"]`);
                    const expBox = document.getElementById(`exp-${item.id}`);
                    if (!card || !expBox) return;

                    card.classList.add(item.is_correct ? "border-success" : "border-danger");
                    expBox.className = `alert ${item.is_correct ? "alert-success" : "alert-danger"
                        } small mt-3 mb-0 apt-explanation-box`;
                    expBox.textContent = `${item.is_correct ? "Correct!" : `Incorrect (Your answer: ${item.selected_text}).`
                        } Correct Answer: ${item.correct_text}\n\n${item.explanation}`;
                });

                const ta = data.timing_analysis || {};
                const noMsgEl = document.getElementById("aptNoTimingMessage");
                const detailsEl = document.getElementById("aptTimingDetails");
                if (noMsgEl && detailsEl) {
                    if (!ta.has_timing_data) {
                        detailsEl.classList.add("d-none");
                        noMsgEl.classList.remove("d-none");
                        noMsgEl.textContent = ta.empty_message || "Per-question timing data was not recorded.";
                    } else {
                        noMsgEl.classList.add("d-none");
                        detailsEl.classList.remove("d-none");
                        const targetsEl = document.getElementById("aptSectionTargetsList");
                        if (targetsEl) {
                            targetsEl.innerHTML = "";
                            (ta.section_pacing_targets || []).forEach((s) => {
                                const div = document.createElement("div");
                                div.className = "p-2 rounded border bg-light small";
                                div.textContent = s.recommendation;
                                targetsEl.appendChild(div);
                            });
                        }
                        const topicsEl = document.getElementById("aptTopicsTimeList");
                        if (topicsEl) {
                            topicsEl.innerHTML = "";
                            (ta.topics_by_time_per_correct || []).forEach((t) => {
                                const li = document.createElement("li");
                                li.className = "list-group-item px-0";
                                li.textContent = `${t.topic}: ${t.display_time_per_correct} (${t.correct_count}/${t.question_count} correct)`;
                                topicsEl.appendChild(li);
                            });
                        }
                        const tlEl = document.getElementById("aptQuestionTimelineList");
                        if (tlEl) {
                            tlEl.innerHTML = "";
                            (ta.timeline || []).forEach((item) => {
                                const li = document.createElement("li");
                                li.className = "list-group-item px-0";
                                li.textContent = `Q${item.question_number} (${item.topic}): ${item.time_spent_seconds != null ? `${item.time_spent_seconds}s` : "—"} — ${item.status_label}`;
                                tlEl.appendChild(li);
                            });
                        }
                    }
                }

                resultsSummary.scrollIntoView({ behavior: "smooth", block: "nearest" });
            } catch (err) {
                isSubmitted = false;
                showBanner("danger", "Network error while grading aptitude test.");
            } finally {
                submitBtn.disabled = false;
                submitBtn.textContent = origLabel;
            }
        });
    }

    bindQuestionTimingListeners();
    activeEnteredAt = Date.now();
    startTimer(currentQuiz.time_limit_seconds);
});
