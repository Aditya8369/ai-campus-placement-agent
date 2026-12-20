import {
  MAX_SCREENING_SECONDS,
  computeQuestionProgressPct,
  countWords,
  evaluateChecklistReadiness,
  formatMmSs,
  formatWordCountLabel,
  stepCountdown,
} from "./modules/screening_timer.js";

function initPhoneScreening() {
  "use strict";

  const root = document.getElementById("phoneScreeningRoot");
  if (!root) return;

  const LOCAL_CHECKLIST_KEY = "phone_screening_checklist_v1";
  const MAX_SECONDS = MAX_SCREENING_SECONDS;

  let questions = [];
  try {
    const raw = document.getElementById("phoneScreeningQuestionsData");
    questions = raw ? JSON.parse(raw.textContent || "[]") : [];
  } catch (_) {
    questions = [];
  }
  if (!questions.length) return;

  let currentIdx = 0;
  let currentMode = "text";
  let timerSecondsLeft = MAX_SECONDS;
  let elapsedSeconds = 0;
  let questionStartElapsed = 0;
  let timerInterval = null;
  let isCallActive = false;

  const answersMap = {};
  questions.forEach((q) => {
    answersMap[q.id] = {
      question_id: q.id,
      answer_text: "",
      mode: "text",
      duration_seconds: null,
    };
  });

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.getAttribute("content")) return meta.getAttribute("content");
    return root.getAttribute("data-csrf-token") || "";
  }

  function escapeHtml(txt) {
    return String(txt || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function refreshChecklistBadge() {
    const checkedIds = checkboxes.filter((cb) => cb.checked).map((cb) => cb.value);
    const readiness = evaluateChecklistReadiness(checkedIds, checkboxes.length);
    if (checklistCountEl) checklistCountEl.textContent = String(readiness.checkedCount);
    if (checklistBadgeEl) {
      checklistBadgeEl.className = `badge rounded-pill ${readiness.isReady ? "bg-success" : "bg-secondary"} px-3 py-2`;
    }
    return checkedIds;
  }

  // Quiet-call checklist persistence
  const checkboxes = Array.from(document.querySelectorAll(".quiet-call-check"));
  const checklistCountEl = document.getElementById("quietChecklistCount");
  const checklistBadgeEl = document.getElementById("quietChecklistBadge");
  const savedNoticeEl = document.getElementById("checklistSavedNotice");

  // Hydrate from localStorage only if server rendered zero checked items
  if (checkboxes.length && checkboxes.every((cb) => !cb.checked)) {
    try {
      const stored = JSON.parse(localStorage.getItem(LOCAL_CHECKLIST_KEY) || "[]");
      if (Array.isArray(stored) && stored.length) {
        checkboxes.forEach((cb) => {
          if (stored.includes(cb.value)) cb.checked = true;
        });
        refreshChecklistBadge();
      }
    } catch (_) {}
  }

  checkboxes.forEach((cb) => {
    cb.addEventListener("change", async () => {
      const checkedIds = refreshChecklistBadge();
      try {
        localStorage.setItem(LOCAL_CHECKLIST_KEY, JSON.stringify(checkedIds));
      } catch (_) {}
      try {
        const headers = { "Content-Type": "application/json" };
        const csrf = getCsrfToken();
        if (csrf) headers["X-CSRFToken"] = csrf;
        await fetch("/api/phone-screening/checklist", {
          method: "POST",
          headers,
          body: JSON.stringify({ checked_ids: checkedIds }),
        });
        if (savedNoticeEl) {
          savedNoticeEl.classList.remove("d-none");
          setTimeout(() => savedNoticeEl.classList.add("d-none"), 1500);
        }
      } catch (_) {}
    });
  });

  // UI refs
  const timerDisplay = document.getElementById("screeningTimerDisplay");
  const progressBar = document.getElementById("screeningProgressBar");
  const topicBadge = document.getElementById("currentTopicBadge");
  const qIndexEl = document.getElementById("currentQuestionIndex");
  const promptEl = document.getElementById("currentRecruiterPrompt");
  const tipEl = document.getElementById("currentQuestionTip");
  const answerInput = document.getElementById("screeningAnswerInput");
  const wordCounter = document.getElementById("screeningWordCounter");
  const btnPrev = document.getElementById("btnPrevQuestion");
  const btnNext = document.getElementById("btnNextQuestion");
  const btnFinish = document.getElementById("btnFinishScreening");
  const btnStartCall = document.getElementById("btnStartScreeningCall");
  const btnResetCall = document.getElementById("btnResetScreeningCall");
  const btnModeText = document.getElementById("btnModeText");
  const btnModeVoice = document.getElementById("btnModeVoice");
  const voicePanel = document.getElementById("voiceModePanel");
  const voiceUnsupportedAlert = document.getElementById("voiceUnsupportedAlert");
  const btnRecordVoice = document.getElementById("btnRecordScreeningVoice");
  const btnStopVoice = document.getElementById("btnStopScreeningVoice");
  const voiceStatusEl = document.getElementById("voiceScreeningStatus");
  const errorBanner = document.getElementById("screeningErrorBanner");

  function updateWordCount() {
    if (!answerInput || !wordCounter) return;
    const count = countWords(answerInput.value);
    wordCounter.textContent = formatWordCountLabel(count);
  }

  function saveCurrentDraft() {
    const q = questions[currentIdx];
    if (!q || !answerInput) return;
    const spent = Math.max(0, elapsedSeconds - questionStartElapsed);
    answersMap[q.id] = {
      question_id: q.id,
      answer_text: answerInput.value,
      mode: answersMap[q.id].mode === "voice" || currentMode === "voice" ? "voice" : "text",
      duration_seconds: spent || answersMap[q.id].duration_seconds,
    };
  }

  function renderQuestion(idx) {
    currentIdx = Math.max(0, Math.min(questions.length - 1, idx));
    const q = questions[currentIdx];
    questionStartElapsed = elapsedSeconds;
    if (topicBadge) topicBadge.textContent = q.topic || "";
    if (qIndexEl) qIndexEl.textContent = String(currentIdx + 1);
    if (promptEl) promptEl.textContent = q.recruiter_prompt || "";
    if (tipEl) {
      tipEl.innerHTML = `<i class="fa-regular fa-lightbulb text-warning me-1" aria-hidden="true"></i>Tip: ${escapeHtml(q.tip || "")}`;
    }
    if (progressBar) {
      const pct = computeQuestionProgressPct(currentIdx, questions.length);
      progressBar.style.width = `${pct}%`;
      progressBar.setAttribute("aria-valuenow", String(currentIdx + 1));
    }
    if (answerInput) {
      answerInput.value = (answersMap[q.id] && answersMap[q.id].answer_text) || "";
      updateWordCount();
    }
    if (btnPrev) btnPrev.disabled = currentIdx === 0;
    if (btnNext) btnNext.disabled = currentIdx === questions.length - 1;
  }

  function startCallTimer() {
    if (isCallActive) return;
    isCallActive = true;
    clearInterval(timerInterval);
    timerInterval = setInterval(() => {
      const tick = stepCountdown(elapsedSeconds, MAX_SECONDS, 1);
      elapsedSeconds = tick.elapsedSeconds;
      timerSecondsLeft = tick.secondsLeft;
      if (timerDisplay) timerDisplay.textContent = tick.formattedTime;
      if (tick.expired) {
        clearInterval(timerInterval);
        isCallActive = false;
        submitScreeningRun();
      }
    }, 1000);
  }

  function resetSimulation() {
    stopVoiceRecognition();
    clearInterval(timerInterval);
    isCallActive = false;
    elapsedSeconds = 0;
    timerSecondsLeft = MAX_SECONDS;
    if (timerDisplay) timerDisplay.textContent = formatMmSs(MAX_SECONDS);
    questions.forEach((q) => {
      answersMap[q.id] = { question_id: q.id, answer_text: "", mode: currentMode, duration_seconds: null };
    });
    renderQuestion(0);
    if (errorBanner) errorBanner.classList.add("d-none");
  }

  // Mode switching (Text / Voice)
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;
  let isRecordingVoice = false;

  if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = "en-US";

    recognition.onresult = (event) => {
      let captured = "";
      for (let i = 0; i < event.results.length; i++) {
        captured += event.results[i][0].transcript;
      }
      if (answerInput) {
        answerInput.value = captured.trim();
        updateWordCount();
        const q = questions[currentIdx];
        if (q) answersMap[q.id].mode = "voice";
      }
    };

    recognition.onerror = (event) => {
      if (voiceStatusEl) {
        voiceStatusEl.textContent = `Voice notice: ${event.error || "unavailable"}. You can continue typing below.`;
      }
      stopVoiceRecognition();
    };

    recognition.onend = () => {
      isRecordingVoice = false;
      if (btnRecordVoice) btnRecordVoice.disabled = false;
      if (btnStopVoice) btnStopVoice.disabled = true;
    };
  }

  function stopVoiceRecognition() {
    if (recognition && isRecordingVoice) {
      try { recognition.stop(); } catch (_) {}
    }
    isRecordingVoice = false;
    if (btnRecordVoice) btnRecordVoice.disabled = false;
    if (btnStopVoice) btnStopVoice.disabled = true;
    if (voiceStatusEl && SpeechRecognition) {
      voiceStatusEl.textContent = "Ready to record (browser speech recognition)";
    }
  }

  function setInputMode(mode) {
    currentMode = mode === "voice" ? "voice" : "text";
    if (btnModeText) {
      btnModeText.classList.toggle("active", currentMode === "text");
      btnModeText.classList.toggle("btn-primary", currentMode === "text");
      btnModeText.classList.toggle("btn-outline-primary", currentMode !== "text");
      btnModeText.setAttribute("aria-pressed", currentMode === "text" ? "true" : "false");
    }
    if (btnModeVoice) {
      btnModeVoice.classList.toggle("active", currentMode === "voice");
      btnModeVoice.classList.toggle("btn-primary", currentMode === "voice");
      btnModeVoice.classList.toggle("btn-outline-primary", currentMode !== "voice");
      btnModeVoice.setAttribute("aria-pressed", currentMode === "voice" ? "true" : "false");
    }
    if (voicePanel) voicePanel.classList.toggle("d-none", currentMode !== "voice");
    if (currentMode === "voice" && !SpeechRecognition) {
      if (voiceUnsupportedAlert) voiceUnsupportedAlert.classList.remove("d-none");
      if (btnRecordVoice) btnRecordVoice.disabled = true;
    } else if (voiceUnsupportedAlert) {
      voiceUnsupportedAlert.classList.add("d-none");
    }
    if (currentMode === "text") {
      stopVoiceRecognition();
    }
  }

  if (btnModeText) btnModeText.addEventListener("click", () => setInputMode("text"));
  if (btnModeVoice) btnModeVoice.addEventListener("click", () => setInputMode("voice"));

  if (btnRecordVoice) {
    btnRecordVoice.addEventListener("click", () => {
      if (!recognition) {
        if (voiceUnsupportedAlert) voiceUnsupportedAlert.classList.remove("d-none");
        return;
      }
      startCallTimer();
      try {
        recognition.start();
        isRecordingVoice = true;
        btnRecordVoice.disabled = true;
        if (btnStopVoice) btnStopVoice.disabled = false;
        if (voiceStatusEl) voiceStatusEl.textContent = "Listening... speak clearly";
      } catch (_) {}
    });
  }

  if (btnStopVoice) {
    btnStopVoice.addEventListener("click", stopVoiceRecognition);
  }

  if (answerInput) {
    answerInput.addEventListener("input", () => {
      startCallTimer();
      updateWordCount();
    });
  }

  if (btnStartCall) {
    btnStartCall.addEventListener("click", () => {
      startCallTimer();
      if (answerInput) answerInput.focus();
    });
  }
  if (btnResetCall) btnResetCall.addEventListener("click", resetSimulation);

  if (btnPrev) {
    btnPrev.addEventListener("click", () => {
      stopVoiceRecognition();
      saveCurrentDraft();
      renderQuestion(currentIdx - 1);
    });
  }
  if (btnNext) {
    btnNext.addEventListener("click", () => {
      stopVoiceRecognition();
      saveCurrentDraft();
      renderQuestion(currentIdx + 1);
    });
  }

  async function submitScreeningRun() {
    stopVoiceRecognition();
    saveCurrentDraft();
    clearInterval(timerInterval);
    isCallActive = false;

    const answersPayload = questions.map((q) => answersMap[q.id]);
    try {
      const headers = { "Content-Type": "application/json" };
      const csrf = getCsrfToken();
      if (csrf) headers["X-CSRFToken"] = csrf;
      const res = await fetch("/api/phone-screening/complete", {
        method: "POST",
        headers,
        body: JSON.stringify({
          answers: answersPayload,
          total_elapsed_seconds: elapsedSeconds,
        }),
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        throw new Error(data.error || "Could not score phone screening.");
      }
      renderReport(data.report);
      if (errorBanner) errorBanner.classList.add("d-none");
    } catch (err) {
      if (errorBanner) {
        errorBanner.textContent = err.message || "Error evaluating phone screening.";
        errorBanner.classList.remove("d-none");
      }
    }
  }

  function renderReport(report) {
    const section = document.getElementById("screeningResultsSection");
    const body = document.getElementById("screeningResultsBody");
    const timingBadge = document.getElementById("screeningTimingBadge");
    if (!section || !body) return;
    section.classList.remove("d-none");
    if (timingBadge) {
      timingBadge.className = `badge rounded-pill ${report.within_five_minutes ? "bg-success" : "bg-warning text-dark"} px-3 py-2`;
      timingBadge.textContent = `${report.total_elapsed_seconds}s / ${report.max_duration_seconds}s (${report.within_five_minutes ? "Under 5 min" : "Over 5 min"})`;
    }

    const strengthsHtml = (report.strengths || [])
      .map((s) => `<li class="text-success small">${escapeHtml(s)}</li>`)
      .join("");
    const improveHtml = (report.improvements || [])
      .map((s) => `<li class="text-warning-emphasis small">${escapeHtml(s)}</li>`)
      .join("");
    const perQHtml = (report.per_question || [])
      .map(
        (pq) => `
        <div class="p-3 rounded-3 border bg-light-subtle mb-2">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-1">
            <strong class="small text-dark">${escapeHtml(pq.topic)} (${escapeHtml(pq.mode)} mode &bull; ${pq.word_count} words)</strong>
            <span class="badge bg-primary-subtle text-primary border rounded-pill">Score: ${pq.overall_score}/10</span>
          </div>
          <div class="small text-secondary mb-1"><strong>Clarity (${pq.clarity_score}/10):</strong> ${escapeHtml(pq.clarity_feedback)}</div>
          <div class="small text-secondary mb-1"><strong>Brevity (${pq.brevity_score}/10):</strong> ${escapeHtml(pq.brevity_feedback)}</div>
          <div class="small text-secondary mb-1"><strong>Professionalism (${pq.professionalism_score}/10):</strong> ${escapeHtml(pq.professionalism_feedback)}</div>
          <details class="small mt-1">
            <summary class="text-primary cursor-pointer">View Sample Strong Response</summary>
            <p class="mb-0 mt-1 text-dark bg-white p-2 rounded border">${escapeHtml(pq.sample_strong_answer)}</p>
          </details>
        </div>
      `
      )
      .join("");

    body.innerHTML = `
      <div class="row g-3 mb-3 text-center">
        <div class="col-6 col-md-3">
          <div class="p-3 rounded-3 border bg-light">
            <small class="text-secondary fw-semibold text-uppercase d-block">Overall</small>
            <div class="fs-3 fw-bold text-primary">${report.overall_score}/10</div>
          </div>
        </div>
        <div class="col-6 col-md-3">
          <div class="p-3 rounded-3 border bg-light">
            <small class="text-secondary fw-semibold text-uppercase d-block">Clarity</small>
            <div class="fs-3 fw-bold text-dark">${report.clarity_score}/10</div>
          </div>
        </div>
        <div class="col-6 col-md-3">
          <div class="p-3 rounded-3 border bg-light">
            <small class="text-secondary fw-semibold text-uppercase d-block">Brevity</small>
            <div class="fs-3 fw-bold text-dark">${report.brevity_score}/10</div>
          </div>
        </div>
        <div class="col-6 col-md-3">
          <div class="p-3 rounded-3 border bg-light">
            <small class="text-secondary fw-semibold text-uppercase d-block">Professionalism</small>
            <div class="fs-3 fw-bold text-dark">${report.professionalism_score}/10</div>
          </div>
        </div>
      </div>
      ${strengthsHtml ? `<div class="mb-2"><strong class="small text-success">Strengths:</strong><ul class="mb-1 ps-3">${strengthsHtml}</ul></div>` : ""}
      ${improveHtml ? `<div class="mb-3"><strong class="small text-warning-emphasis">Focus Next:</strong><ul class="mb-1 ps-3">${improveHtml}</ul></div>` : ""}
      <h3 class="h6 fw-bold mb-2">Question-by-Question Breakdown</h3>
      ${perQHtml}
    `;
    section.scrollIntoView({ behavior: "smooth" });
  }

  if (btnFinish) {
    btnFinish.addEventListener("click", submitScreeningRun);
  }

  renderQuestion(0);
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initPhoneScreening);
  } else {
    initPhoneScreening();
  }
}
