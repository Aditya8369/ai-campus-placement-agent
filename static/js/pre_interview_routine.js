(function () {
  "use strict";

  function initPreInterviewRoutine() {
    var root = document.getElementById("preInterviewRoutinePage");
    if (!root) return;

    var configRaw = root.getAttribute("data-breathing-config") || "{}";
    var config;
    try {
      config = JSON.parse(configRaw);
    } catch (e) {
      config = {};
    }

    var phases = Array.isArray(config.phases) && config.phases.length
      ? config.phases
      : [
          { id: "inhale", short_label: "Inhale", label: "Inhale slowly through your nose", seconds: 4 },
          { id: "hold", short_label: "Hold", label: "Hold gently without tensing shoulders", seconds: 4 },
          { id: "exhale", short_label: "Exhale", label: "Exhale steadily through your mouth", seconds: 4 },
          { id: "rest", short_label: "Rest", label: "Pause naturally before the next breath", seconds: 4 }
        ];

    var totalCycles = Number(config.default_cycles) || 4;
    var cycleSeconds = phases.reduce(function (sum, p) { return sum + (Number(p.seconds) || 4); }, 0);
    var totalSeconds = totalCycles * cycleSeconds;

    var phaseEl = document.getElementById("breathingPhaseLabel");
    var instructionEl = document.getElementById("breathingPhaseInstruction");
    var phaseCountdownEl = document.getElementById("breathingPhaseCountdown");
    var totalRemainingEl = document.getElementById("breathingTotalRemaining");
    var cycleLabelEl = document.getElementById("breathingCycleStatus");
    var progressBarEl = document.getElementById("breathingProgressBar");
    var liveRegionEl = document.getElementById("breathingLiveRegion");

    var btnStart = document.getElementById("btnBreathStart");
    var btnPause = document.getElementById("btnBreathPause");
    var btnReset = document.getElementById("btnBreathReset");

    var timerId = null;
    var isRunning = false;
    var elapsedTotal = 0;
    var lastAnnouncedPhaseKey = "";

    function formatTime(secs) {
      var clamped = Math.max(0, Math.floor(secs));
      var m = Math.floor(clamped / 60);
      var s = clamped % 60;
      return m + ":" + (s < 10 ? "0" : "") + s;
    }

    function announce(msg) {
      if (liveRegionEl && msg) {
        liveRegionEl.textContent = msg;
      }
    }

    function computeState(elapsed) {
      if (elapsed >= totalSeconds) {
        return {
          completed: true,
          cycle: totalCycles,
          phase: phases[phases.length - 1],
          phaseRemaining: 0
        };
      }
      var cycleIndex = Math.floor(elapsed / cycleSeconds);
      var withinCycle = elapsed % cycleSeconds;
      var cursor = 0;
      for (var i = 0; i < phases.length; i++) {
        var dur = Number(phases[i].seconds) || 4;
        if (withinCycle < cursor + dur) {
          return {
            completed: false,
            cycle: cycleIndex + 1,
            phase: phases[i],
            phaseRemaining: cursor + dur - withinCycle
          };
        }
        cursor += dur;
      }
      return { completed: false, cycle: cycleIndex + 1, phase: phases[0], phaseRemaining: Number(phases[0].seconds) || 4 };
    }

    function render(announcePhaseChange) {
      var st = computeState(elapsedTotal);
      var remaining = Math.max(0, totalSeconds - elapsedTotal);
      var pct = totalSeconds > 0 ? Math.min(100, Math.round((elapsedTotal / totalSeconds) * 100)) : 0;

      if (progressBarEl) {
        progressBarEl.style.width = pct + "%";
        progressBarEl.setAttribute("aria-valuenow", String(pct));
      }
      if (totalRemainingEl) {
        totalRemainingEl.textContent = formatTime(remaining);
      }

      if (st.completed) {
        if (phaseEl) phaseEl.textContent = "Complete";
        if (instructionEl) instructionEl.textContent = "Breathing reset finished. Proceed to your self-talk prompt and posture check.";
        if (phaseCountdownEl) phaseCountdownEl.textContent = "0s";
        if (cycleLabelEl) cycleLabelEl.textContent = "Cycle " + totalCycles + " of " + totalCycles + " complete";
        if (btnStart) btnStart.disabled = true;
        if (btnPause) btnPause.disabled = true;
        if (announcePhaseChange) {
          announce("Breathing exercise complete. You are ready for step 2.");
        }
        return;
      }

      if (phaseEl) phaseEl.textContent = st.phase.short_label;
      if (instructionEl) instructionEl.textContent = st.phase.label;
      if (phaseCountdownEl) phaseCountdownEl.textContent = st.phaseRemaining + "s";
      if (cycleLabelEl) cycleLabelEl.textContent = "Cycle " + st.cycle + " of " + totalCycles;

      if (announcePhaseChange) {
        var key = st.cycle + "-" + st.phase.id;
        if (key !== lastAnnouncedPhaseKey) {
          lastAnnouncedPhaseKey = key;
          announce(st.phase.short_label + " for " + st.phase.seconds + " seconds. Cycle " + st.cycle + " of " + totalCycles + ".");
        }
      }
    }

    function stopInterval() {
      if (timerId !== null) {
        clearInterval(timerId);
        timerId = null;
      }
      isRunning = false;
    }

    function startTimer() {
      if (isRunning || elapsedTotal >= totalSeconds) return;
      isRunning = true;
      if (btnStart) {
        btnStart.disabled = true;
        btnStart.textContent = "Running";
      }
      if (btnPause) btnPause.disabled = false;
      render(true);
      timerId = setInterval(function () {
        elapsedTotal += 1;
        if (elapsedTotal >= totalSeconds) {
          elapsedTotal = totalSeconds;
          stopInterval();
          render(true);
          return;
        }
        render(true);
      }, 1000);
    }

    function pauseTimer() {
      if (!isRunning) return;
      stopInterval();
      if (btnStart) {
        btnStart.disabled = false;
        btnStart.textContent = "Resume";
        btnStart.focus();
      }
      if (btnPause) btnPause.disabled = true;
      announce("Breathing timer paused at " + formatTime(totalSeconds - elapsedTotal) + " remaining.");
    }

    function resetTimer() {
      stopInterval();
      elapsedTotal = 0;
      lastAnnouncedPhaseKey = "";
      if (btnStart) {
        btnStart.disabled = false;
        btnStart.textContent = "Start Breathing Timer";
      }
      if (btnPause) btnPause.disabled = true;
      render(false);
      announce("Breathing timer reset to " + formatTime(totalSeconds) + ".");
    }

    if (btnStart) btnStart.addEventListener("click", startTimer);
    if (btnPause) btnPause.addEventListener("click", pauseTimer);
    if (btnReset) btnReset.addEventListener("click", resetTimer);
    render(false);

    // Self-talk prompt selector
    var activePromptEl = document.getElementById("selectedSelfTalkDisplay");
    var promptButtons = document.querySelectorAll(".self-talk-option-btn");
    promptButtons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        promptButtons.forEach(function (other) {
          other.setAttribute("aria-pressed", "false");
          other.classList.remove("btn-primary");
          other.classList.add("btn-outline-primary");
        });
        btn.setAttribute("aria-pressed", "true");
        btn.classList.remove("btn-outline-primary");
        btn.classList.add("btn-primary");
        if (activePromptEl) {
          activePromptEl.textContent = btn.getAttribute("data-prompt-text") || "";
        }
      });
    });

    // 5-Minute Day-Of Checklist counter
    var checkInputs = document.querySelectorAll(".calm-day-of-checkbox");
    var checkCountEl = document.getElementById("dayOfChecklistProgress");
    var checkReadyBadge = document.getElementById("dayOfChecklistReadyBadge");

    function updateChecklistStatus() {
      var total = checkInputs.length;
      var done = 0;
      checkInputs.forEach(function (cb) { if (cb.checked) done += 1; });
      if (checkCountEl) {
        checkCountEl.textContent = done + " of " + total + " completed";
      }
      if (checkReadyBadge) {
        checkReadyBadge.classList.toggle("d-none", done < total || total === 0);
      }
    }

    checkInputs.forEach(function (cb) {
      cb.addEventListener("change", updateChecklistStatus);
    });
    updateChecklistStatus();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initPreInterviewRoutine);
  } else {
    initPreInterviewRoutine();
  }
})();
