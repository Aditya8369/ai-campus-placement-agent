(function () {
  "use strict";

  function initCalmReset() {
    var root = document.getElementById("calmResetPage");
    if (!root) return;

    var rawConfig = root.getAttribute("data-calm-config") || "{}";
    var cfg;
    try {
      cfg = JSON.parse(rawConfig);
    } catch (e) {
      cfg = {};
    }

    var phases = Array.isArray(cfg.phases) && cfg.phases.length
      ? cfg.phases
      : [
          { id: "inhale", short_label: "Inhale", instruction: "Inhale gently through your nose for 4 seconds.", seconds: 4 },
          { id: "hold", short_label: "Hold", instruction: "Hold lightly with relaxed shoulders for 2 seconds.", seconds: 2 },
          { id: "exhale", short_label: "Exhale", instruction: "Exhale steadily through your mouth for 6 seconds.", seconds: 6 },
          { id: "rest", short_label: "Rest", instruction: "Pause calmly before the next breath for 3 seconds.", seconds: 3 }
        ];

    var totalSeconds = Number(cfg.duration_seconds) || 120;
    var cycleSeconds = phases.reduce(function (acc, p) { return acc + (Number(p.seconds) || 4); }, 0);
    var totalCycles = Number(cfg.cycles) || Math.max(1, Math.round(totalSeconds / Math.max(1, cycleSeconds)));

    var orbEl = document.getElementById("calmBreathingOrb");
    var orbLabelEl = document.getElementById("calmOrbLabel");
    var orbSecEl = document.getElementById("calmOrbSeconds");
    var cycleEl = document.getElementById("calmCycleLabel");
    var phaseHeadingEl = document.getElementById("calmPhaseHeading");
    var phaseInstructionEl = document.getElementById("calmPhaseInstruction");
    var totalTimerEl = document.getElementById("calmTotalTimer");
    var progressEl = document.getElementById("calmProgressBar");
    var liveEl = document.getElementById("calmScreenReaderLive");
    var motionNoticeEl = document.getElementById("calmMotionNotice");

    var btnStart = document.getElementById("btnCalmStart");
    var btnPause = document.getElementById("btnCalmPause");
    var btnReset = document.getElementById("btnCalmReset");

    var elapsed = 0;
    var timerId = null;
    var isRunning = false;
    var lastPhaseKey = "";

    function prefersReducedMotion() {
      var docReduced = document.documentElement.getAttribute("data-reduced-motion") === "true";
      var mq = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)").matches : false;
      return docReduced || mq;
    }

    function updateMotionIndicator() {
      if (motionNoticeEl && prefersReducedMotion()) {
        motionNoticeEl.textContent = "Reduced motion active: breathing orb scaling is disabled; follow the clear phase text cues and progress bar.";
      }
    }

    function formatTime(secs) {
      var clamped = Math.max(0, Math.floor(secs));
      var mins = Math.floor(clamped / 60);
      var rem = clamped % 60;
      return mins + ":" + (rem < 10 ? "0" : "") + rem;
    }

    function announce(text) {
      if (liveEl && text) {
        liveEl.textContent = text;
      }
    }

    function computePhaseState(elapsedSec) {
      if (elapsedSec >= totalSeconds) {
        return {
          done: true,
          cycle: totalCycles,
          phase: { id: "done", short_label: "Complete", instruction: "Two-minute reset complete. Review your quick checklist and join when ready.", seconds: 0 },
          phaseRemaining: 0
        };
      }
      var cycleIdx = Math.floor(elapsedSec / cycleSeconds);
      var offset = elapsedSec % cycleSeconds;
      var cursor = 0;
      for (var i = 0; i < phases.length; i++) {
        var dur = Number(phases[i].seconds) || 4;
        if (offset < cursor + dur) {
          return {
            done: false,
            cycle: Math.min(totalCycles, cycleIdx + 1),
            phase: phases[i],
            phaseRemaining: cursor + dur - offset
          };
        }
        cursor += dur;
      }
      return {
        done: false,
        cycle: Math.min(totalCycles, cycleIdx + 1),
        phase: phases[0],
        phaseRemaining: Number(phases[0].seconds) || 4
      };
    }

    function render(shouldAnnounce) {
      var state = computePhaseState(elapsed);
      var remaining = Math.max(0, totalSeconds - elapsed);
      var pct = totalSeconds > 0 ? Math.min(100, Math.round((elapsed / totalSeconds) * 100)) : 0;

      if (progressEl) {
        progressEl.style.width = pct + "%";
        progressEl.setAttribute("aria-valuenow", String(pct));
      }
      if (totalTimerEl) {
        totalTimerEl.textContent = formatTime(remaining);
      }
      if (orbEl) {
        orbEl.setAttribute("data-phase", prefersReducedMotion() ? "reduced" : state.phase.id);
      }

      if (state.done) {
        if (orbLabelEl) orbLabelEl.textContent = "Complete";
        if (orbSecEl) orbSecEl.textContent = "0s";
        if (cycleEl) cycleEl.textContent = "Cycle " + totalCycles + " of " + totalCycles + " complete";
        if (phaseHeadingEl) phaseHeadingEl.textContent = "Reset complete";
        if (phaseInstructionEl) phaseInstructionEl.textContent = state.phase.instruction;
        if (btnStart) btnStart.disabled = true;
        if (btnPause) btnPause.disabled = true;
        if (shouldAnnounce) {
          announce(state.phase.instruction);
        }
        return;
      }

      if (orbLabelEl) orbLabelEl.textContent = isRunning || elapsed > 0 ? state.phase.short_label : "Ready";
      if (orbSecEl) orbSecEl.textContent = state.phaseRemaining + "s";
      if (cycleEl) cycleEl.textContent = "Cycle " + state.cycle + " of " + totalCycles;
      if (phaseHeadingEl) {
        phaseHeadingEl.textContent = isRunning || elapsed > 0 ? state.phase.short_label : "Ready to begin";
      }
      if (phaseInstructionEl) {
        phaseInstructionEl.textContent = (isRunning || elapsed > 0)
          ? state.phase.instruction
          : "Press Start when ready. Follow each step calmly: 4s inhale, 2s hold, 6s exhale, 3s rest.";
      }

      if (shouldAnnounce && isRunning) {
        var key = state.cycle + ":" + state.phase.id;
        if (key !== lastPhaseKey) {
          lastPhaseKey = key;
          announce(
            state.phase.short_label + ". " + state.phase.instruction +
            " Cycle " + state.cycle + " of " + totalCycles + "."
          );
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

    function startBreathing() {
      if (isRunning || elapsed >= totalSeconds) return;
      isRunning = true;
      if (btnStart) {
        btnStart.disabled = true;
        btnStart.textContent = "Running";
      }
      if (btnPause) btnPause.disabled = false;
      render(true);
      timerId = setInterval(function () {
        elapsed += 1;
        if (elapsed >= totalSeconds) {
          elapsed = totalSeconds;
          stopInterval();
          render(true);
          return;
        }
        render(true);
      }, 1000);
    }

    function pauseBreathing() {
      if (!isRunning) return;
      stopInterval();
      if (btnStart) {
        btnStart.disabled = false;
        btnStart.textContent = "Resume";
        btnStart.focus();
      }
      if (btnPause) btnPause.disabled = true;
      announce("Breathing paused with " + formatTime(totalSeconds - elapsed) + " remaining.");
    }

    function resetBreathing() {
      stopInterval();
      elapsed = 0;
      lastPhaseKey = "";
      if (btnStart) {
        btnStart.disabled = false;
        btnStart.textContent = "Start";
      }
      if (btnPause) btnPause.disabled = true;
      if (orbEl) orbEl.setAttribute("data-phase", "ready");
      render(false);
      announce("Breathing reset to 2 minutes.");
    }

    if (btnStart) btnStart.addEventListener("click", startBreathing);
    if (btnPause) btnPause.addEventListener("click", pauseBreathing);
    if (btnReset) btnReset.addEventListener("click", resetBreathing);

    updateMotionIndicator();
    render(false);

    // Purely in-memory checklist counter (zero server or browser storage)
    var checkboxes = document.querySelectorAll(".calm-checklist-item");
    var checklistProgress = document.getElementById("calmChecklistProgress");
    var checklistDoneBanner = document.getElementById("calmChecklistDoneBanner");

    function updateChecklist() {
      var total = checkboxes.length;
      var checkedCount = 0;
      checkboxes.forEach(function (box) {
        if (box.checked) checkedCount += 1;
      });
      if (checklistProgress) {
        checklistProgress.textContent = checkedCount + " of " + total + " checked";
      }
      if (checklistDoneBanner) {
        checklistDoneBanner.classList.toggle("d-none", checkedCount < total || total === 0);
      }
    }

    checkboxes.forEach(function (box) {
      box.addEventListener("change", updateChecklist);
    });
    updateChecklist();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initCalmReset);
  } else {
    initCalmReset();
  }
})();
