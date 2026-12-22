(function () {
  "use strict";

  var banner = document.getElementById("inactivityWarningBanner");
  if (!banner) return;

  var timeoutSec = Number(banner.getAttribute("data-timeout-seconds") || 1800);
  var warningSec = Number(banner.getAttribute("data-warning-seconds") || 120);
  var countdownEl = document.getElementById("inactivityCountdownSeconds");
  var extendBtn = document.getElementById("btnExtendSession");
  var clearBtns = [
    document.getElementById("btnClearMyDataNow"),
    document.getElementById("btnBannerClearNow")
  ];
  var remaining = timeoutSec;
  var lastResetAt = 0;

  function hideBanner() {
    banner.classList.add("d-none");
    banner.classList.remove("d-flex");
  }

  function clearNow() {
    try { sessionStorage.clear(); } catch (e) {}
    document.querySelectorAll("textarea, input[type='file']").forEach(function (el) { el.value = ""; });
    fetch("/api/session/clear-now", { method: "POST" }).catch(function () {});
    hideBanner();
  }

  function extendSession() {
    remaining = timeoutSec;
    hideBanner();
    fetch("/api/session/extend", { method: "POST" }).catch(function () {});
  }

  function resetOnActivity() {
    var nowMs = Date.now();
    if (nowMs - lastResetAt < 1000) return;
    lastResetAt = nowMs;
    remaining = timeoutSec;
    if (!banner.classList.contains("d-none")) hideBanner();
  }

  if (extendBtn) extendBtn.addEventListener("click", extendSession);
  clearBtns.forEach(function (b) { if (b) b.addEventListener("click", clearNow); });

  ["keydown", "pointerdown", "scroll", "mousemove", "touchstart"].forEach(function (evt) {
    document.addEventListener(evt, resetOnActivity, { passive: true });
  });

  setInterval(function () {
    remaining -= 1;
    if (remaining <= 0) {
      clearNow();
      remaining = timeoutSec;
      return;
    }
    if (remaining <= warningSec) {
      banner.classList.remove("d-none");
      banner.classList.add("d-flex");
      if (countdownEl) countdownEl.textContent = String(remaining);
    }
  }, 1000);
})();
