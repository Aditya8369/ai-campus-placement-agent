/**
 * Browser-Only Pronunciation & Self-Intro Practice (#1952)
 * ========================================================
 * - Uses Web Speech API (window.speechSynthesis) for normal (1.0x) and slow (0.65x) playback.
 * - Uses MediaRecorder + URL.createObjectURL strictly in the browser; zero audio is uploaded.
 * - Shows clear alerts when SpeechSynthesis or MediaRecorder is unsupported.
 */
(function (root, factory) {
  if (typeof module !== "undefined" && module.exports) {
    module.exports = factory();
  } else {
    var api = factory();
    root.PronunciationPractice = api;
    if (typeof document !== "undefined") {
      if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", api.init);
      } else {
        api.init();
      }
    }
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var NORMAL_RATE = 1.0;
  var SLOW_RATE = 0.65;

  var mediaRecorder = null;
  var activeStream = null;
  var recordedChunks = [];
  var recordedObjectUrl = null;
  var timerInterval = null;
  var recordingSeconds = 0;

  function isTtsSupported() {
    return (
      typeof window !== "undefined" &&
      "speechSynthesis" in window &&
      typeof window.SpeechSynthesisUtterance === "function"
    );
  }

  function isRecordingSupported() {
    return (
      typeof navigator !== "undefined" &&
      !!navigator.mediaDevices &&
      typeof navigator.mediaDevices.getUserMedia === "function" &&
      typeof window !== "undefined" &&
      typeof window.MediaRecorder === "function"
    );
  }

  function getCsrfToken() {
    if (typeof document === "undefined") return "";
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function speakText(text, speedMode) {
    var cleanText = String(text || "").trim();
    if (!cleanText) return false;
    if (!isTtsSupported()) {
      showTtsUnsupported();
      return false;
    }

    var rate = speedMode === "slow" ? SLOW_RATE : NORMAL_RATE;
    var synth = window.speechSynthesis;
    synth.cancel();

    var utterance = new window.SpeechSynthesisUtterance(cleanText);
    utterance.rate = rate;
    utterance.lang = "en-US";

    var statusEl = document.getElementById("ttsStatusText");
    if (statusEl) {
      statusEl.textContent =
        'Playing "' + cleanText + '" at ' + (speedMode === "slow" ? "slow (0.65x)" : "normal (1.0x)") + " speed.";
    }
    utterance.onend = function () {
      if (statusEl) statusEl.textContent = "Playback finished.";
    };
    synth.speak(utterance);
    return true;
  }

  function showTtsUnsupported() {
    var alertEl = document.getElementById("ttsUnsupportedAlert");
    if (alertEl) alertEl.classList.remove("d-none");
    document.querySelectorAll(".btn-tts-normal, .btn-tts-slow, .btn-practice-play").forEach(function (btn) {
      btn.disabled = true;
    });
  }

  function showRecordingUnsupported(customMsg) {
    var alertEl = document.getElementById("recordingUnsupportedAlert");
    if (alertEl) {
      if (customMsg) {
        var msgSpan = alertEl.querySelector(".recording-unsupported-msg");
        if (msgSpan) msgSpan.textContent = customMsg;
      }
      alertEl.classList.remove("d-none");
    }
    var startBtn = document.getElementById("btnStartPracticeRecord");
    if (startBtn) startBtn.disabled = true;
  }

  function setPracticeTarget(label, spokenText) {
    var targetLabelEl = document.getElementById("practiceTargetLabel");
    var targetInput = document.getElementById("practiceTargetText");
    if (targetLabelEl) targetLabelEl.textContent = label;
    if (targetInput) targetInput.value = spokenText || label;
  }

  function releaseAudioResources() {
    if (timerInterval) {
      clearInterval(timerInterval);
      timerInterval = null;
    }
    if (activeStream && typeof activeStream.getTracks === "function") {
      activeStream.getTracks().forEach(function (track) {
        track.stop();
      });
      activeStream = null;
    }
  }

  function clearRecordedAudio() {
    if (recordedObjectUrl && typeof URL !== "undefined" && typeof URL.revokeObjectURL === "function") {
      URL.revokeObjectURL(recordedObjectUrl);
      recordedObjectUrl = null;
    }
    recordedChunks = [];
    var audioEl = document.getElementById("userRecordingAudio");
    if (audioEl) {
      audioEl.pause();
      audioEl.removeAttribute("src");
      audioEl.classList.add("d-none");
    }
    var clearBtn = document.getElementById("btnClearPracticeRecord");
    if (clearBtn) clearBtn.disabled = true;
    var statusEl = document.getElementById("recordingStatusText");
    if (statusEl) statusEl.textContent = "Recording cleared from browser memory.";
  }

  async function startRecording() {
    if (!isRecordingSupported()) {
      showRecordingUnsupported();
      return false;
    }

    clearRecordedAudio();
    var startBtn = document.getElementById("btnStartPracticeRecord");
    var stopBtn = document.getElementById("btnStopPracticeRecord");
    var timerEl = document.getElementById("practiceRecordingTimer");
    var statusEl = document.getElementById("recordingStatusText");

    try {
      activeStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      recordedChunks = [];
      mediaRecorder = new window.MediaRecorder(activeStream);

      mediaRecorder.ondataavailable = function (event) {
        if (event.data && event.data.size > 0) {
          recordedChunks.push(event.data);
        }
      };

      mediaRecorder.onstop = function () {
        var mimeType = (mediaRecorder && mediaRecorder.mimeType) || "audio/webm";
        var blob = new Blob(recordedChunks, { type: mimeType });
        recordedObjectUrl = URL.createObjectURL(blob);
        var audioEl = document.getElementById("userRecordingAudio");
        if (audioEl) {
          audioEl.src = recordedObjectUrl;
          audioEl.classList.remove("d-none");
        }
        var clearBtn = document.getElementById("btnClearPracticeRecord");
        if (clearBtn) clearBtn.disabled = false;
        if (statusEl) {
          statusEl.textContent = "Recording ready in browser memory (never uploaded). Listen below to compare.";
        }
        releaseAudioResources();
      };

      mediaRecorder.start();
      recordingSeconds = 0;
      if (timerEl) timerEl.textContent = "00:00";
      if (startBtn) startBtn.disabled = true;
      if (stopBtn) stopBtn.disabled = false;
      if (statusEl) statusEl.textContent = "Recording locally in your browser...";

      timerInterval = setInterval(function () {
        recordingSeconds += 1;
        var mins = String(Math.floor(recordingSeconds / 60)).padStart(2, "0");
        var secs = String(recordingSeconds % 60).padStart(2, "0");
        if (timerEl) timerEl.textContent = mins + ":" + secs;
      }, 1000);
      return true;
    } catch (err) {
      releaseAudioResources();
      showRecordingUnsupported(
        "Microphone access is unavailable or blocked. Allow microphone permission in your browser to record locally."
      );
      return false;
    }
  }

  function stopRecording() {
    var startBtn = document.getElementById("btnStartPracticeRecord");
    var stopBtn = document.getElementById("btnStopPracticeRecord");
    if (startBtn) startBtn.disabled = false;
    if (stopBtn) stopBtn.disabled = true;
    if (mediaRecorder && mediaRecorder.state !== "inactive") {
      mediaRecorder.stop();
    } else {
      releaseAudioResources();
    }
  }

  function createCustomTermElement(item) {
    var col = document.createElement("div");
    col.className = "col-md-6 custom-term-card";
    col.setAttribute("data-term-id", item.id);
    var ttsAllowedAttr = isTtsSupported() ? "" : " disabled";
    var spoken = item.spoken_text || item.term;

    col.innerHTML =
      '<div class="card border shadow-sm h-100 rounded-3">' +
      '<div class="card-body d-flex flex-column justify-content-between gap-2">' +
      '<div>' +
      '<div class="d-flex justify-content-between align-items-start gap-2">' +
      '<div>' +
      '<span class="badge bg-info-subtle text-info-emphasis border border-info-subtle mb-1">' +
      escapeHtml(item.category || "My Name & Terms") +
      "</span>" +
      '<h4 class="h6 fw-bold mb-0">' +
      escapeHtml(item.term) +
      "</h4></div>" +
      '<button type="button" class="btn btn-outline-danger btn-sm btn-delete-custom-term" data-term-id="' +
      escapeHtml(item.id) +
      '" aria-label="Remove custom term"><i class="fa-solid fa-trash-can"></i></button></div>' +
      (item.phonetic
        ? '<div class="small text-muted mt-1">Guide: <code>' + escapeHtml(item.phonetic) + "</code></div>"
        : "") +
      "</div>" +
      '<div class="d-flex flex-wrap gap-2 pt-2 border-top">' +
      '<button type="button" class="btn btn-primary btn-sm btn-tts-normal" data-spoken="' +
      escapeHtml(spoken) +
      '"' +
      ttsAllowedAttr +
      '><i class="fa-solid fa-volume-high me-1"></i>Normal (1.0x)</button>' +
      '<button type="button" class="btn btn-outline-primary btn-sm btn-tts-slow" data-spoken="' +
      escapeHtml(spoken) +
      '"' +
      ttsAllowedAttr +
      '><i class="fa-solid fa-gauge-simple-low me-1"></i>Slow (0.65x)</button>' +
      '<button type="button" class="btn btn-outline-secondary btn-sm btn-select-practice" data-label="' +
      escapeHtml(item.term) +
      '" data-spoken="' +
      escapeHtml(spoken) +
      '">Practice</button>' +
      "</div></div></div>";
    return col;
  }

  function bindTermInteractions(scopeEl) {
    var rootEl = scopeEl || document;
    rootEl.querySelectorAll(".btn-tts-normal").forEach(function (btn) {
      btn.addEventListener("click", function () {
        speakText(this.getAttribute("data-spoken") || "", "normal");
      });
    });
    rootEl.querySelectorAll(".btn-tts-slow").forEach(function (btn) {
      btn.addEventListener("click", function () {
        speakText(this.getAttribute("data-spoken") || "", "slow");
      });
    });
    rootEl.querySelectorAll(".btn-select-practice").forEach(function (btn) {
      btn.addEventListener("click", function () {
        setPracticeTarget(
          this.getAttribute("data-label") || "",
          this.getAttribute("data-spoken") || ""
        );
      });
    });
    rootEl.querySelectorAll(".btn-delete-custom-term").forEach(function (btn) {
      btn.addEventListener("click", async function () {
        var termId = this.getAttribute("data-term-id");
        if (!termId) return;
        var csrfToken = getCsrfToken();
        var headers = {};
        if (csrfToken) headers["X-CSRFToken"] = csrfToken;
        try {
          var res = await fetch("/api/pronunciation-practice/terms/" + encodeURIComponent(termId), {
            method: "DELETE",
            headers: headers,
          });
          var data = await res.json();
          if (data && data.success) {
            var card = this.closest(".custom-term-card");
            if (card) card.remove();
          }
        } catch (err) {
          // Ignore transient delete error cleanly
        }
      });
    });
  }

  function initCustomTermForm() {
    var form = document.getElementById("customTermForm");
    if (!form) return;
    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      var termInput = document.getElementById("customTermInput");
      var phoneticInput = document.getElementById("customPhoneticInput");
      var categoryInput = document.getElementById("customCategoryInput");
      var statusEl = document.getElementById("customTermStatus");

      var termVal = termInput ? termInput.value.trim() : "";
      if (!termVal) return;

      var headers = { "Content-Type": "application/json" };
      var csrfToken = getCsrfToken();
      if (csrfToken) headers["X-CSRFToken"] = csrfToken;

      try {
        var res = await fetch("/api/pronunciation-practice/terms", {
          method: "POST",
          headers: headers,
          body: JSON.stringify({
            term: termVal,
            phonetic: phoneticInput ? phoneticInput.value.trim() : "",
            category: categoryInput ? categoryInput.value.trim() : "My Name & Terms",
          }),
        });
        var data = await res.json();
        if (data && data.success && data.term) {
          var list = document.getElementById("customTermsList");
          var emptyMsg = document.getElementById("customTermsEmpty");
          if (emptyMsg) emptyMsg.classList.add("d-none");
          if (list) {
            var card = createCustomTermElement(data.term);
            list.prepend(card);
            bindTermInteractions(card);
          }
          setPracticeTarget(data.term.term, data.term.spoken_text || data.term.term);
          form.reset();
          if (statusEl) statusEl.textContent = "Added \"" + data.term.term + "\" to your practice list.";
        } else if (statusEl) {
          statusEl.textContent = (data && data.error) || "Could not add term.";
        }
      } catch (err) {
        if (statusEl) statusEl.textContent = "Network error saving custom term.";
      }
    });
  }

  function init() {
    if (!isTtsSupported()) {
      showTtsUnsupported();
    }
    if (!isRecordingSupported()) {
      showRecordingUnsupported();
    }

    bindTermInteractions(document);
    initCustomTermForm();

    var categoryFilter = document.getElementById("termCategoryFilter");
    if (categoryFilter) {
      categoryFilter.addEventListener("change", function () {
        var selected = this.value;
        document.querySelectorAll(".curated-term-card").forEach(function (card) {
          var cat = card.getAttribute("data-category") || "";
          card.classList.toggle("d-none", !!selected && cat !== selected);
        });
      });
    }

    var playNormalBtn = document.getElementById("btnPracticePlayNormal");
    var playSlowBtn = document.getElementById("btnPracticePlaySlow");
    var targetInput = document.getElementById("practiceTargetText");
    if (playNormalBtn && targetInput) {
      playNormalBtn.addEventListener("click", function () {
        speakText(targetInput.value, "normal");
      });
    }
    if (playSlowBtn && targetInput) {
      playSlowBtn.addEventListener("click", function () {
        speakText(targetInput.value, "slow");
      });
    }

    var startRecBtn = document.getElementById("btnStartPracticeRecord");
    var stopRecBtn = document.getElementById("btnStopPracticeRecord");
    var clearRecBtn = document.getElementById("btnClearPracticeRecord");
    if (startRecBtn) startRecBtn.addEventListener("click", startRecording);
    if (stopRecBtn) stopRecBtn.addEventListener("click", stopRecording);
    if (clearRecBtn) clearRecBtn.addEventListener("click", clearRecordedAudio);
  }

  return {
    NORMAL_RATE: NORMAL_RATE,
    SLOW_RATE: SLOW_RATE,
    isTtsSupported: isTtsSupported,
    isRecordingSupported: isRecordingSupported,
    speakText: speakText,
    init: init,
  };
});
