(function () {
  "use strict";

  function escapeTextHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function filterNonVerbalQuestions(questions, subtype, difficulty) {
    const cleanSub = String(subtype || "all").trim().toLowerCase();
    const cleanDiff = String(difficulty || "all").trim().toLowerCase();
    return (questions || []).filter((q) => {
      if (cleanSub !== "all" && String(q.subtype || "").toLowerCase() !== cleanSub) {
        return false;
      }
      if (cleanDiff !== "all" && String(q.difficulty || "").toLowerCase() !== cleanDiff) {
        return false;
      }
      return true;
    });
  }

  function formatMmSs(totalSeconds) {
    const sec = Math.max(0, Math.floor(Number(totalSeconds) || 0));
    const mins = Math.floor(sec / 60);
    const rem = sec % 60;
    return String(mins).padStart(2, "0") + ":" + String(rem).padStart(2, "0");
  }

  function evaluateAnswer(question, selectedIndex) {
    const expected = Number(question.correct_index);
    const picked = Number(selectedIndex);
    return {
      questionId: question.id,
      selectedIndex: picked,
      correctIndex: expected,
      isCorrect: picked === expected,
      explanation: question.explanation || "",
    };
  }

  function initNonVerbalPage() {
    if (typeof document === "undefined") {
      return;
    }

    const qEl = document.getElementById("nvQuestionsJson");
    const subEl = document.getElementById("nvSubtypesJson");
    const gridEl = document.getElementById("nvChoicesGrid");
    if (!qEl || !gridEl) {
      return;
    }

    let allQuestions = [];
    let subtypes = [];
    try {
      allQuestions = JSON.parse(qEl.textContent || "[]");
      subtypes = JSON.parse((subEl && subEl.textContent) || "[]");
    } catch (e) {
      allQuestions = [];
      subtypes = [];
    }

    const subTitleMap = new Map();
    subtypes.forEach((s) => {
      if (s && s.key) {
        subTitleMap.set(s.key, s.title || s.key);
      }
    });

    const subButtons = Array.from(document.querySelectorAll(".nv-subtype-btn"));
    const diffSelect = document.getElementById("nvDifficultySelect");
    const positionEl = document.getElementById("nvPositionText");
    const scoreEl = document.getElementById("nvScoreText");
    const btnRestart = document.getElementById("btnNvResetSession");
    const subtypeBadge = document.getElementById("nvQuestionSubtypeBadge");
    const diffBadge = document.getElementById("nvQuestionDiffBadge");
    const promptEl = document.getElementById("nvPromptText");
    const stimulusEl = document.getElementById("nvStimulusContainer");
    const explanationEl = document.getElementById("nvExplanationBox");
    const btnPrev = document.getElementById("btnNvPrev");
    const btnNext = document.getElementById("btnNvNext");
    const liveEl = document.getElementById("nvLiveRegion");

    const timerDisplay = document.getElementById("nvTimerDisplay");
    const timedBadge = document.getElementById("nvTimedAlertBadge");
    const btnTimerStart = document.getElementById("btnNvTimerStart");
    const btnTimerPause = document.getElementById("btnNvTimerPause");
    const btnTimerReset = document.getElementById("btnNvTimerReset");

    let activeSubtype = "all";
    const activeBtn = subButtons.find((b) => b.classList.contains("active"));
    if (activeBtn && activeBtn.dataset.subtype) {
      activeSubtype = activeBtn.dataset.subtype;
    }
    let activeDifficulty = diffSelect ? diffSelect.value : "all";
    let filtered = filterNonVerbalQuestions(allQuestions, activeSubtype, activeDifficulty);
    let currentIndex = 0;
    let answeredMap = {};

    let totalTimerSec = Math.max(60, filtered.length * 45);
    let remainingSec = totalTimerSec;
    let timerHandle = null;

    function announce(msg) {
      if (liveEl) {
        liveEl.textContent = msg;
      }
    }

    function updateTimerUi() {
      if (timerDisplay) {
        timerDisplay.textContent = formatMmSs(remainingSec);
      }
    }

    function pauseTimer() {
      if (timerHandle) {
        clearInterval(timerHandle);
        timerHandle = null;
      }
    }

    function startTimer() {
      if (timerHandle || remainingSec <= 0) {
        return;
      }
      timerHandle = setInterval(() => {
        remainingSec -= 1;
        updateTimerUi();
        if (remainingSec <= 0) {
          pauseTimer();
          if (timedBadge) {
            timedBadge.classList.remove("d-none");
          }
          announce("Timed practice countdown finished.");
        }
      }, 1000);
    }

    function resetTimer() {
      pauseTimer();
      totalTimerSec = Math.max(60, filtered.length * 45);
      remainingSec = totalTimerSec;
      if (timedBadge) {
        timedBadge.classList.add("d-none");
      }
      updateTimerUi();
    }

    function updateHeaderCounts() {
      const answeredIds = Object.keys(answeredMap);
      const correctCount = answeredIds.filter((id) => answeredMap[id].isCorrect).length;
      if (positionEl) {
        positionEl.textContent =
          filtered.length > 0 ? `${currentIndex + 1} of ${filtered.length}` : "0 of 0";
      }
      if (scoreEl) {
        scoreEl.textContent = `${correctCount} / ${answeredIds.length}`;
      }
    }

    function renderQuestion() {
      updateHeaderCounts();
      if (explanationEl) {
        explanationEl.className = "d-none alert rounded-4 mb-3";
        explanationEl.innerHTML = "";
      }

      if (filtered.length === 0) {
        if (promptEl) {
          promptEl.textContent = "No questions match the selected subtype and difficulty.";
        }
        if (stimulusEl) {
          stimulusEl.innerHTML = "";
        }
        gridEl.innerHTML = "";
        return;
      }

      if (currentIndex >= filtered.length) {
        currentIndex = 0;
      }
      if (currentIndex < 0) {
        currentIndex = filtered.length - 1;
      }

      const q = filtered[currentIndex];
      if (subtypeBadge) {
        subtypeBadge.textContent = subTitleMap.get(q.subtype) || q.subtype;
      }
      if (diffBadge) {
        diffBadge.textContent = q.difficulty;
      }
      if (promptEl) {
        promptEl.textContent = q.prompt;
      }

      if (stimulusEl) {
        if (Array.isArray(q.series_frames) && q.series_frames.length > 0) {
          const arrowJoiner =
            "<span class=\"fw-bold text-primary fs-5 px-1\" aria-hidden=\"true\">&rarr;</span>";
          const frames = q.series_frames
            .map((fr, idx) => {
              return (
                "<div class=\"text-center\">" +
                fr.svg +
                `<div class="small text-muted mt-1">Step ${idx + 1}</div>` +
                `<span class="visually-hidden">${escapeTextHtml(fr.alt)}</span>` +
                "</div>"
              );
            })
            .join(arrowJoiner);
          stimulusEl.classList.remove("d-none");
          stimulusEl.innerHTML =
            frames +
            arrowJoiner +
            "<div class=\"d-flex align-items-center justify-content-center border border-2 " +
            "border-primary rounded-3 bg-white fw-bold fs-4 text-primary\" " +
            "style=\"width:100px;height:100px;\" aria-label=\"Missing fifth figure\">?</div>";
        } else if (q.prompt_figure && q.prompt_figure.svg) {
          stimulusEl.classList.remove("d-none");
          stimulusEl.innerHTML =
            "<div class=\"text-center\">" +
            q.prompt_figure.svg +
            `<p class="small text-muted mb-0 mt-1">${escapeTextHtml(q.prompt_figure.alt)}</p>` +
            "</div>";
        } else {
          stimulusEl.classList.add("d-none");
          stimulusEl.innerHTML = "";
        }
      }

      const existing = answeredMap[q.id];
      gridEl.innerHTML = (q.choices || [])
        .map((ch, idx) => {
          const letter = String.fromCharCode(65 + idx);
          let cardCls = "btn-outline-secondary bg-white";
          if (existing) {
            if (idx === existing.correctIndex) {
              cardCls = "btn-outline-success bg-success-subtle border-2";
            } else if (idx === existing.selectedIndex && !existing.isCorrect) {
              cardCls = "btn-outline-danger bg-danger-subtle border-2";
            }
          }
          const disabledAttr = existing ? "disabled" : "";
          return (
            "<div class=\"col-6 col-md-3\">" +
            `<button type="button" class="btn ${cardCls} w-100 h-100 rounded-4 p-3 ` +
            `d-flex flex-column align-items-center gap-2 nv-option-btn" ` +
            `data-opt-idx="${idx}" aria-label="Option ${letter}: ${escapeTextHtml(ch.alt)}" ` +
            `${disabledAttr}>` +
            `<span class="badge bg-dark rounded-pill">Option ${letter}</span>` +
            `<div class="nv-svg-slot">${ch.svg}</div>` +
            `<span class="small text-dark">${escapeTextHtml(ch.alt)}</span>` +
            "</button></div>"
          );
        })
        .join("");

      Array.from(gridEl.querySelectorAll(".nv-option-btn")).forEach((btn) => {
        btn.addEventListener("click", () => {
          if (answeredMap[q.id]) {
            return;
          }
          if (!timerHandle) {
            startTimer();
          }
          const result = evaluateAnswer(q, Number(btn.dataset.optIdx));
          answeredMap[q.id] = result;
          renderQuestion();
        });
      });

      if (existing && explanationEl) {
        explanationEl.classList.remove("d-none");
        explanationEl.classList.add(existing.isCorrect ? "alert-success" : "alert-warning");
        const verdict = existing.isCorrect
          ? "Correct!"
          : `Incorrect &mdash; Correct Option: ${String.fromCharCode(65 + existing.correctIndex)}`;
        explanationEl.innerHTML =
          `<div class="fw-bold mb-1">${verdict}</div>` +
          `<div><strong>Pattern Explanation:</strong> ` +
          `${escapeTextHtml(existing.explanation)}</div>`;
        announce(`${verdict}. ${existing.explanation}`);
      }

      if (btnPrev) {
        btnPrev.disabled = filtered.length <= 1;
      }
      if (btnNext) {
        btnNext.disabled = filtered.length <= 1;
      }
    }

    function applyFilterChange() {
      filtered = filterNonVerbalQuestions(allQuestions, activeSubtype, activeDifficulty);
      currentIndex = 0;
      resetTimer();
      renderQuestion();
      announce(`Loaded ${filtered.length} non-verbal reasoning questions.`);
    }

    subButtons.forEach((btn) => {
      btn.addEventListener("click", function () {
        subButtons.forEach((b) => {
          b.classList.remove("btn-primary", "active");
          b.classList.add("btn-outline-primary");
        });
        this.classList.remove("btn-outline-primary");
        this.classList.add("btn-primary", "active");
        activeSubtype = this.dataset.subtype || "all";
        applyFilterChange();
      });
    });

    if (diffSelect) {
      diffSelect.addEventListener("change", function () {
        activeDifficulty = this.value || "all";
        applyFilterChange();
      });
    }

    if (btnPrev) {
      btnPrev.addEventListener("click", () => {
        currentIndex -= 1;
        renderQuestion();
      });
    }
    if (btnNext) {
      btnNext.addEventListener("click", () => {
        currentIndex += 1;
        renderQuestion();
      });
    }
    if (btnRestart) {
      btnRestart.addEventListener("click", () => {
        answeredMap = {};
        currentIndex = 0;
        resetTimer();
        renderQuestion();
      });
    }
    if (btnTimerStart) {
      btnTimerStart.addEventListener("click", startTimer);
    }
    if (btnTimerPause) {
      btnTimerPause.addEventListener("click", pauseTimer);
    }
    if (btnTimerReset) {
      btnTimerReset.addEventListener("click", resetTimer);
    }

    resetTimer();
    renderQuestion();
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", initNonVerbalPage);
    } else {
      initNonVerbalPage();
    }
  }

  const exported = {
    filterNonVerbalQuestions: filterNonVerbalQuestions,
    evaluateAnswer: evaluateAnswer,
    formatMmSs: formatMmSs,
  };

  if (typeof window !== "undefined") {
    window.NonVerbalAptitude = exported;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = exported;
  }
})();
