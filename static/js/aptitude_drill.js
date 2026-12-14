document.addEventListener("DOMContentLoaded", () => {
    const timerDisplay = document.getElementById("aptTimerDisplay");
    const startTimerBtn = document.getElementById("btnStartAptTimer");
    const pauseTimerBtn = document.getElementById("btnPauseAptTimer");
    const resetTimerBtn = document.getElementById("btnResetAptTimer");

    const drillForm = document.getElementById("aptitudeDrillForm");
    const questionsContainer = document.getElementById("aptQuestionsContainer");
    const shuffleBtn = document.getElementById("btnShuffleAptQuestions");
    const scoreBanner = document.getElementById("aptScoreResultsBanner");
    const alertBanner = document.getElementById("aptAlertBanner");

    let initialSeconds = parseInt(timerDisplay?.dataset.initialSeconds || "480", 10);
    let remainingSeconds = initialSeconds;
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
        } else if (remainingSeconds <= 45) {
            timerDisplay.className = "badge bg-warning text-dark fs-5 font-monospace";
        } else {
            timerDisplay.className = "badge bg-primary fs-5 font-monospace";
        }
    }

    function pauseTimer() {
        if (intervalId) {
            clearInterval(intervalId);
            intervalId = null;
        }
    }

    function startTimer() {
        if (intervalId) return;
        if (remainingSeconds <= 0) remainingSeconds = initialSeconds;
        intervalId = setInterval(() => {
            if (remainingSeconds > 0) {
                remainingSeconds -= 1;
                renderTimer();
            } else {
                pauseTimer();
                submitAndGrade();
            }
        }, 1000);
    }

    function resetTimer(newDurationSeconds) {
        pauseTimer();
        if (typeof newDurationSeconds === "number" && newDurationSeconds > 0) {
            initialSeconds = newDurationSeconds;
        }
        remainingSeconds = initialSeconds;
        if (alertBanner) alertBanner.classList.add("d-none");
        renderTimer();
    }

    function renderQuestionCards(questions) {
        if (!questionsContainer) return;
        if (scoreBanner) scoreBanner.classList.add("d-none");

        questionsContainer.innerHTML = (questions || [])
            .map((q) => {
                const optsHtml = (q.options || [])
                    .map(
                        (opt) => `
            <div class="col-md-6">
              <div class="form-check border rounded p-2 ps-4">
                <input
                  class="form-check-input apt-option-radio"
                  type="radio"
                  name="apt_q_${escapeHtml(q.id)}"
                  id="aopt-${escapeHtml(q.id)}-${opt.index}"
                  value="${opt.index}">
                <label class="form-check-label small" for="aopt-${escapeHtml(q.id)}-${opt.index}">
                  ${escapeHtml(opt.text)}
                </label>
              </div>
            </div>`
                    )
                    .join("");

                return `
          <fieldset class="card shadow-sm apt-question-card" data-question-id="${escapeHtml(q.id)}">
            <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
              <strong class="small">Question ${q.question_number}</strong>
              <div class="d-flex gap-1">
                <span class="badge bg-light text-dark border">${escapeHtml(q.category_label)}</span>
                <span class="badge bg-secondary">${escapeHtml(q.difficulty)}</span>
              </div>
            </div>
            <div class="card-body">
              <legend class="float-none w-auto h6 fw-bold mb-3">${escapeHtml(q.prompt)}</legend>
              <div class="row g-2">${optsHtml}</div>
              <div class="mt-3 d-none apt-shortcut-box" id="sol-${escapeHtml(q.id)}"></div>
            </div>
          </fieldset>`;
            })
            .join("");
    }

    async function reloadQuestions(shuffle = false) {
        const activeBtn = document.querySelector(".apt-cat-btn.active");
        const category = activeBtn ? activeBtn.dataset.category : "all";
        const params = new URLSearchParams({
            category,
            ...(shuffle ? { shuffle: "1" } : {}),
        });

        const resp = await fetch(`/api/aptitude-drill/questions?${params.toString()}`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            resetTimer(data.recommended_seconds || 480);
            renderQuestionCards(data.questions);
        }
    }

    document.querySelectorAll(".apt-cat-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            document.querySelectorAll(".apt-cat-btn").forEach((b) => {
                b.classList.remove("active", "btn-primary");
                b.classList.add("btn-outline-primary");
            });
            btn.classList.remove("btn-outline-primary");
            btn.classList.add("active", "btn-primary");
            await reloadQuestions(false);
        });
    });

    if (shuffleBtn) {
        shuffleBtn.addEventListener("click", () => reloadQuestions(true));
    }

    async function submitAndGrade() {
        pauseTimer();
        const elapsed_seconds = Math.max(1, initialSeconds - remainingSeconds);
        const cards = Array.from(document.querySelectorAll(".apt-question-card"));
        const answers = cards.map((card) => {
            const qid = card.dataset.questionId;
            const checked = card.querySelector(".apt-option-radio:checked");
            return {
                question_id: qid,
                selected_index: checked ? parseInt(checked.value, 10) : null,
            };
        });

        const resp = await fetch("/api/aptitude-drill/grade", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify({ answers, elapsed_seconds }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Could not grade aptitude drill.");
            return;
        }

        if (alertBanner) alertBanner.classList.add("d-none");
        if (scoreBanner) {
            scoreBanner.classList.remove("d-none");
            document.getElementById(
                "aptScoreBadge"
            ).textContent = `${data.score} / ${data.total} (${data.accuracy_pct}% | ${data.avg_seconds_per_question}s/q)`;
            document.getElementById("aptPaceVerdictText").textContent = data.pace_verdict;

            const topicRow = document.getElementById("aptTopicBreakdownRow");
            if (topicRow) {
                topicRow.innerHTML = (data.topic_breakdown || [])
                    .map(
                        (t) => `
            <div class="col-md-3">
              <div class="border rounded p-2 bg-body-tertiary small">
                <div class="fw-bold">${escapeHtml(t.category_label)}</div>
                <div>${t.correct} / ${t.total} (${t.accuracy_pct}%)</div>
              </div>
            </div>`
                    )
                    .join("");
            }
        }

        (data.results || []).forEach((res) => {
            const card = document.querySelector(`.apt-question-card[data-question-id="${res.id}"]`);
            const solBox = document.getElementById(`sol-${res.id}`);
            if (!card || !solBox) return;

            card.classList.remove("border-success", "border-danger");
            card.classList.add(res.is_correct ? "border-success" : "border-danger");

            const stepsHtml = (res.shortcut_steps || [])
                .map((st) => `<li>${escapeHtml(st)}</li>`)
                .join("");

            solBox.className = `mt-3 alert ${res.is_correct ? "alert-success" : "alert-danger"
                } small mb-0 apt-shortcut-box`;
            solBox.innerHTML = `
        <div class="fw-bold mb-1">
          ${res.is_correct ? "Correct!" : `Incorrect — Correct Option: ${escapeHtml(res.correct_text)}`}
        </div>
        <div class="fw-semibold mb-1">Step-by-Step Shortcut Method:</div>
        <ul class="mb-0 ps-3">${stepsHtml}</ul>`;
        });

        if (scoreBanner) {
            scoreBanner.scrollIntoView({ behavior: "smooth", block: "nearest" });
        }
    }

    if (drillForm) {
        drillForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            await submitAndGrade();
        });
    }

    if (startTimerBtn) startTimerBtn.addEventListener("click", startTimer);
    if (pauseTimerBtn) pauseTimerBtn.addEventListener("click", pauseTimer);
    if (resetTimerBtn) resetTimerBtn.addEventListener("click", () => resetTimer());

    renderTimer();
});
