(function () {
  "use strict";

  function describeMediaError(err) {
    var name = err && err.name ? String(err.name) : "";
    if (name === "NotAllowedError" || name === "PermissionDeniedError" || name === "SecurityError") {
      return (
        "Camera or microphone permission was denied. Please allow camera and microphone access " +
        "in your browser site settings (lock icon near the address bar) and try again."
      );
    }
    if (name === "NotFoundError" || name === "DevicesNotFoundError") {
      return "No camera or microphone was detected on this device. Connect a webcam and mic, then retry.";
    }
    if (name === "NotReadableError" || name === "TrackStartError") {
      return "Your camera or microphone is currently busy in another app. Close other video apps and retry.";
    }
    if (name === "MediaDevicesUnsupported") {
      return "Your browser does not support camera/microphone recording here. Use a modern Chromium/Firefox browser over HTTPS or localhost.";
    }
    return "Unable to access camera or microphone (" + (name || "unknown error") + "). Check device permissions and try again.";
  }

  function initAsyncVideoRehearsal() {
    var root = document.getElementById("asyncVideoRehearsalPage");
    if (!root) return;

    var cfgRaw = root.getAttribute("data-rehearsal-config") || "{}";
    var config;
    try {
      config = JSON.parse(cfgRaw);
    } catch (e) {
      config = {};
    }

    var PREP_SECONDS = Number(config.prep_seconds) || 30;
    var ANSWER_SECONDS = Number(config.answer_seconds) || 90;
    var MAX_RETAKES = typeof config.max_retakes_per_question === "number" ? config.max_retakes_per_question : 1;
    var UPLOAD_TO_SERVER = false; // Recordings stay strictly local in browser memory

    var questions = Array.isArray(config.questions) ? config.questions : [];
    var currentIndex = 0;
    var retakesByQuestion = {};
    var attemptsByQuestion = {};

    var phase = "idle"; // idle | prep | recording | review
    var prepRemaining = PREP_SECONDS;
    var recordRemaining = ANSWER_SECONDS;
    var intervalId = null;
    var activeStream = null;
    var mediaRecorder = null;
    var recordedChunks = [];
    var currentObjectUrl = null;

    var questionCounterEl = document.getElementById("rehearsalQuestionCounter");
    var questionCategoryEl = document.getElementById("rehearsalQuestionCategory");
    var questionPromptEl = document.getElementById("rehearsalQuestionPrompt");
    var questionTipEl = document.getElementById("rehearsalQuestionTip");
    var retakesBadgeEl = document.getElementById("retakesRemainingBadge");

    var phaseBadgeEl = document.getElementById("rehearsalPhaseBadge");
    var prepValueEl = document.getElementById("prepCountdownValue");
    var recordValueEl = document.getElementById("recordCountdownValue");
    var liveRegionEl = document.getElementById("rehearsalLiveRegion");

    var permissionAlertEl = document.getElementById("mediaPermissionAlert");
    var liveVideoEl = document.getElementById("liveCameraPreview");
    var playbackVideoEl = document.getElementById("recordedPlaybackVideo");
    var previewPlaceholderEl = document.getElementById("cameraPlaceholder");
    var downloadLinkEl = document.getElementById("btnDownloadLocalRecording");
    var selfReviewSectionEl = document.getElementById("selfReviewSection");

    var btnStart = document.getElementById("btnStartRehearsal");
    var btnSkipPrep = document.getElementById("btnSkipPrepNow");
    var btnStopEarly = document.getElementById("btnStopRecordingEarly");
    var btnRetake = document.getElementById("btnRetakeQuestion");
    var btnPrev = document.getElementById("btnPrevQuestion");
    var btnNext = document.getElementById("btnNextQuestion");

    function announce(msg) {
      if (liveRegionEl && msg) {
        liveRegionEl.textContent = msg;
      }
    }

    function clearTimers() {
      if (intervalId !== null) {
        clearInterval(intervalId);
        intervalId = null;
      }
    }

    function stopTracks() {
      if (activeStream && typeof activeStream.getTracks === "function") {
        activeStream.getTracks().forEach(function (track) {
          try { track.stop(); } catch (e) {}
        });
      }
      activeStream = null;
      if (liveVideoEl) {
        liveVideoEl.srcObject = null;
      }
    }

    function revokeCurrentRecording() {
      if (currentObjectUrl && typeof URL !== "undefined" && URL.revokeObjectURL) {
        try { URL.revokeObjectURL(currentObjectUrl); } catch (e) {}
      }
      currentObjectUrl = null;
      if (playbackVideoEl) {
        playbackVideoEl.removeAttribute("src");
        playbackVideoEl.classList.add("d-none");
      }
      if (downloadLinkEl) {
        downloadLinkEl.classList.add("d-none");
        downloadLinkEl.removeAttribute("href");
      }
    }

    function currentQuestion() {
      return questions[currentIndex] || { id: "q_0", category: "General", prompt: "", tip: "" };
    }

    function formatClock(secs) {
      var clamped = Math.max(0, Math.floor(secs));
      var m = Math.floor(clamped / 60);
      var s = clamped % 60;
      return m + ":" + (s < 10 ? "0" : "") + s;
    }

    function hidePermissionAlert() {
      if (permissionAlertEl) {
        permissionAlertEl.classList.add("d-none");
        permissionAlertEl.textContent = "";
      }
    }

    function showPermissionAlert(msg) {
      if (permissionAlertEl) {
        permissionAlertEl.textContent = msg;
        permissionAlertEl.classList.remove("d-none");
      }
    }

    function updateUI() {
      var q = currentQuestion();
      var retakesUsed = retakesByQuestion[q.id] || 0;
      var retakesLeft = Math.max(0, MAX_RETAKES - retakesUsed);
      var attemptsDone = attemptsByQuestion[q.id] || 0;

      if (questionCounterEl) questionCounterEl.textContent = "Question " + (currentIndex + 1) + " of " + questions.length;
      if (questionCategoryEl) questionCategoryEl.textContent = q.category || "Prompt";
      if (questionPromptEl) questionPromptEl.textContent = q.prompt || "";
      if (questionTipEl) questionTipEl.textContent = q.tip || "";
      if (retakesBadgeEl) {
        retakesBadgeEl.textContent = retakesLeft === 1
          ? "1 retake left for this question"
          : "0 retakes left for this question";
      }

      if (prepValueEl) prepValueEl.textContent = formatClock(prepRemaining);
      if (recordValueEl) recordValueEl.textContent = formatClock(recordRemaining);

      if (phaseBadgeEl) {
        if (phase === "prep") phaseBadgeEl.textContent = "Phase: 30s Preparation";
        else if (phase === "recording") phaseBadgeEl.textContent = "Phase: Recording Answer (Local Only)";
        else if (phase === "review") phaseBadgeEl.textContent = "Phase: Local Playback & Self-Review";
        else phaseBadgeEl.textContent = "Phase: Ready";
      }

      if (btnStart) btnStart.classList.toggle("d-none", phase !== "idle");
      if (btnSkipPrep) btnSkipPrep.classList.toggle("d-none", phase !== "prep");
      if (btnStopEarly) btnStopEarly.classList.toggle("d-none", phase !== "recording");
      if (btnRetake) {
        btnRetake.classList.toggle("d-none", phase !== "review");
        btnRetake.disabled = retakesLeft <= 0 || attemptsDone === 0;
        btnRetake.textContent = retakesLeft > 0
          ? "Retake Question (" + retakesLeft + " left)"
          : "Retake Limit Reached (0 left)";
      }

      if (selfReviewSectionEl) {
        selfReviewSectionEl.classList.toggle("d-none", phase !== "review");
      }

      if (liveVideoEl) liveVideoEl.classList.toggle("d-none", !(phase === "prep" || phase === "recording"));
      if (previewPlaceholderEl) {
        previewPlaceholderEl.classList.toggle("d-none", phase === "prep" || phase === "recording" || phase === "review");
      }

      if (btnPrev) btnPrev.disabled = currentIndex <= 0 || phase === "prep" || phase === "recording";
      if (btnNext) btnNext.disabled = currentIndex >= questions.length - 1 || phase === "prep" || phase === "recording";
    }

    function beginRecordingPhase() {
      clearTimers();
      phase = "recording";
      recordRemaining = ANSWER_SECONDS;
      recordedChunks = [];
      announce("Preparation finished. Recording started for 90 seconds locally in browser.");

      if (!activeStream || typeof MediaRecorder === "undefined") {
        showPermissionAlert(describeMediaError({ name: "MediaDevicesUnsupported" }));
        stopTracks();
        phase = "idle";
        updateUI();
        return;
      }

      try {
        mediaRecorder = new MediaRecorder(activeStream);
      } catch (recErr) {
        showPermissionAlert(describeMediaError(recErr));
        stopTracks();
        phase = "idle";
        updateUI();
        return;
      }

      mediaRecorder.ondataavailable = function (event) {
        if (event && event.data && event.data.size > 0) {
          recordedChunks.push(event.data);
        }
      };

      mediaRecorder.onstop = function () {
        clearTimers();
        stopTracks();
        var q = currentQuestion();
        attemptsByQuestion[q.id] = (attemptsByQuestion[q.id] || 0) + 1;

        var blob = new Blob(recordedChunks, { type: (mediaRecorder && mediaRecorder.mimeType) || "video/webm" });
        revokeCurrentRecording();
        if (typeof URL !== "undefined" && URL.createObjectURL && !UPLOAD_TO_SERVER) {
          currentObjectUrl = URL.createObjectURL(blob);
          if (playbackVideoEl) {
            playbackVideoEl.src = currentObjectUrl;
            playbackVideoEl.classList.remove("d-none");
          }
          if (downloadLinkEl) {
            downloadLinkEl.href = currentObjectUrl;
            downloadLinkEl.download = q.id + "-attempt.webm";
            downloadLinkEl.classList.remove("d-none");
          }
        }
        phase = "review";
        updateUI();
        announce("Recording stopped automatically and kept locally for your self-review.");
      };

      mediaRecorder.start();
      updateUI();

      intervalId = setInterval(function () {
        recordRemaining -= 1;
        if (recordRemaining <= 0) {
          recordRemaining = 0;
          stopRecordingPhase();
          return;
        }
        if (recordValueEl) recordValueEl.textContent = formatClock(recordRemaining);
      }, 1000);
    }

    function stopRecordingPhase() {
      clearTimers();
      if (mediaRecorder && mediaRecorder.state !== "inactive") {
        try {
          mediaRecorder.stop();
        } catch (e) {
          stopTracks();
          phase = "review";
          updateUI();
        }
      } else {
        stopTracks();
        phase = "review";
        updateUI();
      }
    }

    function beginPrepPhase() {
      clearTimers();
      phase = "prep";
      prepRemaining = PREP_SECONDS;
      recordRemaining = ANSWER_SECONDS;
      updateUI();
      announce("30-second preparation countdown started.");

      intervalId = setInterval(function () {
        prepRemaining -= 1;
        if (prepRemaining <= 0) {
          prepRemaining = 0;
          beginRecordingPhase();
          return;
        }
        if (prepValueEl) prepValueEl.textContent = formatClock(prepRemaining);
      }, 1000);
    }

    async function requestCameraAndStartPrep() {
      hidePermissionAlert();
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
        showPermissionAlert(describeMediaError({ name: "MediaDevicesUnsupported" }));
        announce("Camera or microphone recording is unavailable in this browser.");
        return;
      }

      stopTracks();
      revokeCurrentRecording();

      try {
        activeStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
        if (liveVideoEl) {
          liveVideoEl.srcObject = activeStream;
        }
        beginPrepPhase();
      } catch (err) {
        stopTracks();
        var msg = describeMediaError(err);
        showPermissionAlert(msg);
        announce(msg);
        phase = "idle";
        updateUI();
      }
    }

    function resetQuestionState() {
      clearTimers();
      if (mediaRecorder && mediaRecorder.state !== "inactive") {
        try { mediaRecorder.onstop = null; mediaRecorder.stop(); } catch (e) {}
      }
      stopTracks();
      revokeCurrentRecording();
      document.querySelectorAll(".self-review-checkbox").forEach(function (cb) { cb.checked = false; });
      phase = "idle";
      prepRemaining = PREP_SECONDS;
      recordRemaining = ANSWER_SECONDS;
      hidePermissionAlert();
      updateUI();
    }

    if (btnStart) btnStart.addEventListener("click", requestCameraAndStartPrep);
    if (btnSkipPrep) btnSkipPrep.addEventListener("click", beginRecordingPhase);
    if (btnStopEarly) btnStopEarly.addEventListener("click", stopRecordingPhase);

    if (btnRetake) {
      btnRetake.addEventListener("click", function () {
        var q = currentQuestion();
        var used = retakesByQuestion[q.id] || 0;
        if (used >= MAX_RETAKES) {
          return;
        }
        retakesByQuestion[q.id] = used + 1;
        document.querySelectorAll(".self-review-checkbox").forEach(function (cb) { cb.checked = false; });
        requestCameraAndStartPrep();
      });
    }

    if (btnPrev) {
      btnPrev.addEventListener("click", function () {
        if (currentIndex > 0) {
          currentIndex -= 1;
          resetQuestionState();
        }
      });
    }

    if (btnNext) {
      btnNext.addEventListener("click", function () {
        if (currentIndex < questions.length - 1) {
          currentIndex += 1;
          resetQuestionState();
        }
      });
    }

    window.addEventListener("beforeunload", function () {
      clearTimers();
      stopTracks();
      revokeCurrentRecording();
    });

    updateUI();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAsyncVideoRehearsal);
  } else {
    initAsyncVideoRehearsal();
  }
})();
